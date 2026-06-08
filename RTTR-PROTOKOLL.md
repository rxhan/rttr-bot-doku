# Return to the Roots (RTTR) – Client-Server-Protokoll

Vollständige Beschreibung des Netzwerkprotokolls zwischen Spielclient und
Spielserver von *Return to the Roots* (s25client).

> **Quelle:** Diese Dokumentation basiert ausschließlich auf der originalen
> Codebasis des RTTR-Repositories
> [`Return-To-The-Roots/s25client`](https://github.com/Return-To-The-Roots/s25client)
> sowie der Netzwerkbibliothek
> [`Return-To-The-Roots/libutil`](https://github.com/Return-To-The-Roots/libutil).
> Die maßgeblichen Dateien sind:
>
> | Datei | Inhalt |
> |-------|--------|
> | `libs/network/src/MessageHandler.cpp` (libutil) | Wire-Framing (Header), Senden/Empfangen |
> | `libs/network/include/s25util/Message.h` (libutil) | Basisklasse `Message` |
> | `libs/network/include/s25util/Protocol.h` (libutil) | Steuer-IDs `NMS_nullptr_MSG`, `NMS_DEAD_MSG` |
> | `s25util/Serializer.{h,cpp}` | Serialisierung der Nutzdaten |
> | `libs/s25main/network/GameProtocol.h` | Message-IDs, Handshake-Reihenfolge, Konstanten |
> | `libs/s25main/network/GameMessage.{h,cpp}` | `GameMessage`, `GameMessageWithPlayer`, Factory |
> | `libs/s25main/network/GameMessages.h` | Definition aller Lobby-/Spiel-Nachrichten |
> | `libs/s25main/network/GameMessage_Chat.{h,cpp}` | Chat-Nachricht |
> | `libs/s25main/network/GameMessage_GameCommand.cpp` | Spielbefehle (In-Game) |
> | `libs/s25main/network/PlayerGameCommands.cpp` | Befehlsbündel + Checksumme |
> | `libs/s25main/AsyncChecksum.cpp` | Lockstep-Checksumme |
> | `libs/s25main/{BasePlayerInfo,PlayerInfo,JoinPlayerInfo}.cpp` | Spielerinfos für `NMS_PLAYER_LIST` |

---

## 1. Überblick

RTTR ist eine **deterministische Lockstep-Engine**. Der Server (Host) ist
Schiedsrichter über den Spielfluss; jeder Client simuliert das Spiel lokal und
synchron. Das Netzwerkprotokoll deckt drei Phasen ab:

1. **Verbindungs-/Versions-Handshake** – Client meldet sich an, Server prüft Typ,
   Version und Passwort.
2. **Lobby-/Konfigurationsphase** – Kartenübertragung, Checksummenabgleich,
   Spielername, Volk, Team, Farbe, Bereitschaft.
3. **In-Game-Phase** – Network Frames (NWF), Spielbefehle, Checksummenabgleich,
   Pause/Geschwindigkeit, Async-Erkennung.

Das Protokoll ist **nachrichtenbasiert** über eine einzige **TCP-Verbindung**.
Jede Nachricht besteht aus einem festen Header und einem variabel langen Body.

---

## 2. Transportschicht

* **Protokoll:** TCP (zuverlässig, geordnet). Eine Verbindung pro Client.
* **Standardports:**
  * `3665` – Spielserver (Host/Direct/LAN)
  * `3666` – Lobby-Server (`lobby.rttr.info`)
* **Maximale Nachrichtengröße:** 64 KiB. Größere Nachrichten werden vom Sender
  verworfen (`MessageHandler::send` gibt `-1` zurück):

  ```cpp
  if(ser.GetLength() > 64 * 1024) { /* BIG OOPS! ... */ return -1; }
  ```

* **Map-Paketgröße:** Kartendaten werden in Stücken zu `MAP_PART_SIZE = 512`
  Byte übertragen (`GameProtocol.h`). Hinweis im Code: *„IPV4 garantiert nur
  maximal 576!!“*

---

## 3. Nachrichtenrahmen (Wire-Framing)

Definiert in `MessageHandler.cpp` (libutil):

```cpp
struct MsgHeader
{
    // Use little endian here for backwards compatibility.
    boost::endian::little_uint16_t msgId;
    boost::endian::little_int32_t  msgLen;
};
```

### Aufbau einer Nachricht auf dem Draht

```
+-------------------+-------------------------+-----------------------------+
|  msgId (2 Byte)   |     msgLen (4 Byte)     |     Body (msgLen Byte)      |
|  uint16, LITTLE   |     int32,  LITTLE      |     Serializer-Nutzdaten    |
+-------------------+-------------------------+-----------------------------+
        \__________ 6 Byte Header (fixe Größe) __________/
```

* **`msgId`** – Nachrichtentyp, siehe [Message-IDs](#5-message-ids).
* **`msgLen`** – Länge **nur des Bodys** in Byte (ohne Header). Signed `int32`;
  ein negativer Wert beim Empfang löst eine `runtime_error`-Exception aus
  (Schutz vor Integer-Overflow).
* **`Body`** – mit dem `Serializer` kodierte Nutzdaten der konkreten Nachricht.

> ⚠️ **Wichtiger Endianness-Hinweis:** Der **Header** (`msgId`, `msgLen`) ist
> **Little-Endian**. Der **Body** wird vom `Serializer` jedoch in
> **Big-Endian** (Network Byte Order) geschrieben – siehe [Abschnitt 4](#4-serialisierung-der-nutzdaten).
> Diese Mischung ist historisch bedingt (Kommentar im Code:
> *„TODO: Use correct order“*).

### Sende-Ablauf (`MessageHandler::send`)

1. Platzhalter-Header in den Serializer schreiben.
2. `msg.Serialize(ser)` hängt den Body an.
3. `msgId` und `msgLen = packetLen - sizeof(header)` setzen, Header
   nachträglich überschreiben.
4. Gesamten Block in einem `Socket::Send` versenden.

### Empfangs-Ablauf (`MessageHandler::recv`)

1. Warten, bis mindestens `sizeof(header)` = 6 Byte verfügbar sind.
2. Header lesen (`peek`), `msgLen` prüfen (`< 0` → Exception).
3. Warten, bis `msgLen + 6` Byte vollständig vorliegen.
4. Header endgültig konsumieren, dann `msgLen` Body-Bytes in einen `Serializer`
   lesen.
5. Über die Factory (`createMsg`, → `GameMessage::create_game`) das passende
   Nachrichtenobjekt erzeugen und `Deserialize(ser)` aufrufen.

Fehlercodes von `recv` (Parameter `error`):

| Code | Bedeutung |
|-----:|-----------|
| `-1` | Fataler Fehler |
| `0`  | Socket beschäftigt / Erfolg |
| `1`  | Keine Nachricht verfügbar |
| `2`  | Unvollständig |
| `3`  | Unvollständiger Header |
| `4`  | Unvollständige Daten |

---

## 4. Serialisierung der Nutzdaten (`Serializer`)

Der `Serializer` (`s25util/Serializer.{h,cpp}`) ist ein FIFO-Puffer: `Push…`
schreibt ans Ende, `Pop…` liest vom Anfang. Mehrbyte-Werte werden über
`libendian::ConvertEndianess<true>` in **Big-Endian** umgewandelt.

### Primitive Typen

| Methode | Wire-Format | Bytes |
|---------|-------------|------:|
| `PushSignedChar` / `PushUnsignedChar` | int8 / uint8 | 1 |
| `PushSignedShort` / `PushUnsignedShort` | int16 / uint16, **Big-Endian** | 2 |
| `PushSignedInt` / `PushUnsignedInt` | int32 / uint32, **Big-Endian** | 4 |
| `PushBool` | uint8 (`0` oder `1`) | 1 |
| `PushVarSize` | LEB128-Variable-Länge (siehe unten) | 1–5 |
| `PushString` | `VarSize(len)` + `len` Byte UTF-8 | var |
| `PushLongString` | `uint32 len` (Big-Endian) + `len` Byte UTF-8 | 4 + n |
| `PushRawData` | rohe Bytes | n |

### `PushVarSize` / `PopVarSize` (LEB128)

7 Nutzbits pro Byte, das höchste Bit (`0x80`) signalisiert „weitere Bytes
folgen“. Maximal 5 Byte (sonst `runtime_error`):

```cpp
void Serializer::PushVarSize(uint32_t i) {
    do {
        uint8_t curVal = i & 0x7F;   // 7 Bit
        i >>= 7;
        if(i) curVal |= 0x80;        // Fortsetzungsbit
        Push(curVal);
    } while(i);
}
```

### Strings

* **`PushString`** – Längenpräfix als `VarSize` (LEB128), dann die UTF-8-Bytes.
  Wird für die meisten kurzen Strings genutzt (Spielername, Passwort, Chat,
  Kartenname).
* **`PushLongString`** – Längenpräfix als fixer `uint32` (Big-Endian), dann die
  Bytes. Wird u. a. für die Server-Revision und Spielerinfo-Strings genutzt.

### Enums

Enums werden über `helpers::pushEnum<T>` / `popEnum<T>` als der angegebene
Ganzzahltyp serialisiert (meist `uint8`, bei `Server_TypeOK` als `uint32`,
bei `Server_Type` als `uint16`).

---

## 5. Message-IDs

Definiert in `GameProtocol.h` (Spiel-Nachrichten) und `Protocol.h` (Basis):

### Basis / Steuerung (`Protocol.h`)

| Name | ID | Bedeutung |
|------|----|-----------|
| `NMS_nullptr_MSG` | `0x0000` | Null-Nachricht (ignorieren) |
| `NMS_DEAD_MSG` | `0xFFFF` | Verbindungsende / Disconnect |

### Kern

| Name | ID | Richtung | Bedeutung |
|------|----|----------|-----------|
| `NMS_PING` | `0x0001` | S→C | Ping (Heartbeat) |
| `NMS_PONG` | `0x0002` | C→S | Antwort auf Ping |

### Server / Lobby (`0x01xx`)

| Name | ID | Bedeutung |
|------|----|-----------|
| `NMS_SERVER_TYPE` | `0x0101` | Servertyp + Version |
| `NMS_SERVER_TYPEOK` | `0x0102` | Typ/Version akzeptiert? |
| `NMS_SERVER_PASSWORD` | `0x0103` | Passwort / Passwort-OK |
| `NMS_SERVER_NAME` | `0x0104` | Servername |
| `NMS_SERVER_START` | `0x0105` | Spiel startet |
| `NMS_CHAT` | `0x0106` | Chat (Ziel + Text) |
| `NMS_SERVER_ASYNC` | `0x0107` | Async erkannt (Checksummen aller Spieler) |
| `NMS_COUNTDOWN` | `0x0108` | Countdown bis Spielstart |
| `NMS_CANCEL_COUNTDOWN` | `0x0109` | Countdown abgebrochen |

### Spieler (`0x02xx`)

| Name | ID | Bedeutung |
|------|----|-----------|
| `NMS_PLAYER_ID` | `0x0201` | zugewiesene Spieler-/Slot-ID |
| `NMS_PLAYER_NAME` | `0x0202` | Spielername setzen |
| `NMS_PLAYER_PORTRAIT` | `0x0203` | Porträt-Index |
| `NMS_PLAYER_LIST` | `0x0204` | komplette Spielerliste |
| `NMS_PLAYER_STATE` | `0x0205` | Slot-Zustand (frei/belegt/KI) |
| `NMS_PLAYER_NATION` | `0x0206` | Volk |
| `NMS_PLAYER_TEAM` | `0x0207` | Team |
| `NMS_PLAYER_COLOR` | `0x0208` | Farbe |
| `NMS_PLAYER_KICKED` | `0x0209` | Spieler gekickt |
| `NMS_PLAYER_PING` | `0x020A` | Ping eines Spielers |
| `NMS_PLAYER_NEW` | `0x020B` | neuer Spieler beigetreten |
| `NMS_PLAYER_READY` | `0x020C` | Bereitschafts-Status |
| `NMS_PLAYER_SWAP` | `0x020D` | zwei Slots tauschen |
| `NMS_PLAYER_SWAP_CONFIRM` | `0x020E` | Tausch bestätigt |

### Karte (`0x03xx`)

| Name | ID | Bedeutung |
|------|----|-----------|
| `NMS_MAP_NAME` | `0x0301` | Kartenname (historisch) |
| `NMS_MAP_INFO` | `0x0302` | Karten-Metadaten |
| `NMS_MAP_REQUEST` | `0x0303` | Karte/Info anfordern |
| `NMS_MAP_DATA` | `0x0304` | Kartendaten-Chunk |
| `NMS_MAP_CHECKSUM` | `0x0305` | Karten-Checksumme (C→S) |
| `NMS_MAP_CHECKSUMOK` | `0x0306` | Checksumme akzeptiert? (S→C) |

### In-Game (`0x04xx`)

| Name | ID | Bedeutung |
|------|----|-----------|
| `NMS_SERVER_NWF_DONE` | `0x0401` | Network-Frame abgeschlossen |
| `NMS_GAMECOMMANDS` | `0x0402` | Spielbefehle + Checksumme |
| `NMS_PAUSE` | `0x0403` | Pause an/aus |
| `NMS_SKIP_TO_GF` | `0x0404` | zu Game-Frame springen |
| `NMS_SERVER_SPEED` | `0x0405` | Spielgeschwindigkeit |

### Sonstiges (`0x05xx`, `0x06xx`)

| Name | ID | Bedeutung |
|------|----|-----------|
| `NMS_GGS_CHANGE` | `0x0501` | globale Spieleinstellungen geändert |
| `NMS_REMOVE_LUA` | `0x0502` | Lua-Skript entfernen |
| `NMS_GET_ASYNC_LOG` | `0x0600` | Async-Log anfordern |
| `NMS_ASYNC_LOG` | `0x0601` | Async-Log senden |

> Die Factory `GameMessage::create_game(id)` (in `GameMessage.cpp`) bildet jede
> ID auf die konkrete Klasse ab; unbekannte IDs fallen auf `create_base` zurück
> (`NMS_nullptr_MSG`, `NMS_DEAD_MSG`).

---

## 6. Nachrichten-Basisklassen

### `Message` (libutil)

```cpp
class Message {
    uint16_t msgId_;
public:
    virtual void Serialize(Serializer&) const {}
    virtual void Deserialize(Serializer&) {}
    unsigned short getId() const { return msgId_; }
    virtual bool run(MessageInterface* callback, unsigned id) = 0;
};
```

### `GameMessage` (s25main)

Erweitert `Message` um die ID des **absendenden Spielers** (nur serverseitig
relevant). Der Standard-Body von `GameMessage` ist leer; abgeleitete Klassen
hängen ihre Felder an.

```cpp
class GameMessage : public Message {
public:
    uint8_t senderPlayerID = 0xFF;   // wird beim Empfang vom Server gesetzt
    virtual bool Run(GameMessageInterface* callback) const = 0;
};
```

### `GameMessageWithPlayer`

Variante mit einem **explizit serialisierten** Spieler-Slot als erstem
Body-Feld (`GameMessage.cpp`):

```cpp
void GameMessageWithPlayer::Serialize(Serializer& ser) const {
    Message::Serialize(ser);
    ser.PushUnsignedChar(player);   // 1 Byte Slot-ID, 0xFF = NO_PLAYER_ID
}
```

Das Feld `player` (1 Byte) steht damit **immer am Anfang des Bodys** bei allen
`NMS_PLAYER_*`-Nachrichten, dem Chat und den Spielbefehlen.

---

## 7. Verbindungsaufbau und Handshake

Die dokumentierte Reihenfolge stammt aus dem Kommentarblock in `GameProtocol.h`
(`Reihenfolge bei Client` / `Reihenfolge bei Server`) und den konkreten
Nachrichtenklassen. `bc` = Broadcast an alle, `tc` = an das eigene Team,
`ec` = an die Gegner.

### Ablaufdiagramm

```
Client                                   Server (Host)
  |                                          |
  |------------- TCP connect --------------->|
  |                                          |
  |<------------- NMS_PLAYER_ID -------------|  Slot zugewiesen
  |                                          |
  |--- NMS_SERVER_TYPE (Typ + Revision) ---->|
  |<--- NMS_SERVER_TYPEOK (Status) ----------|  kick, wenn !=Ok
  |                                          |
  |--- NMS_SERVER_PASSWORD (Passwort) ------>|
  |<--- NMS_SERVER_PASSWORD ("true"/"false")-|  kick bei falschem Passwort
  |                                          |
  |--- NMS_MAP_REQUEST (requestInfo=true) -->|
  |<--- NMS_MAP_INFO (Name, Typ, Längen) ----|
  |   [Karte nicht lokal vorhanden:]         |
  |--- NMS_MAP_REQUEST (requestInfo=false) ->|
  |<--- NMS_MAP_DATA (Chunks, je 512 B) -----|  (bzip2-komprimiert)
  |                                          |
  |--- NMS_MAP_CHECKSUM (map+lua CRC) ------>|
  |<--- NMS_MAP_CHECKSUMOK (correct?) -------|  kick bei falscher Checksumme
  |        << Slot wird "aktiv" >>           |
  |                                          |
  |--- NMS_PLAYER_NAME ---------------------->|
  |--- NMS_PLAYER_PORTRAIT ------------------>|
  |<-- bc NMS_PLAYER_NEW --------------------|
  |<-- NMS_SERVER_NAME ----------------------|
  |<-- NMS_PLAYER_LIST ----------------------|
  |<-- NMS_GGS_CHANGE -----------------------|
  |                                          |
  |   [Lobby: Volk/Team/Farbe wählen]        |
  |<->  NMS_PLAYER_NATION/TEAM/COLOR  <------>|  jeweils per Broadcast bestätigt
  |                                          |
  |--- NMS_PLAYER_READY (ready=true) -------->|
  |<-- bc NMS_PLAYER_READY -------------------|
  |                                          |
  |<-- NMS_COUNTDOWN (n..0) ------------------|  Host startet
  |<-- NMS_SERVER_START (randInit,nwf,delay)-|
  |        << In-Game-Phase >>               |
```

> **Kritische Reihenfolge-Regel (Slot-Zustand):** Der Server hält den Slot eines
> neu verbundenen Clients in einem *„gerade verbunden“*-Zustand, bis er
> `NMS_MAP_CHECKSUM` akzeptiert hat. Erst danach darf der Client
> spielerbezogene Nachrichten (`PLAYER_NAME`, `PORTRAIT`, `NATION`, `TEAM`,
> `COLOR`, `READY`) senden. Die Karten-Handshake-Phase **muss** also zuerst
> abgeschlossen sein.

### Server-Sicht (aus `GameProtocol.h`)

```
connect              --> NMS_PLAYER_ID
NMS_SERVER_TYPE      --> NMS_SERVER_TYPE(OK), (!ok) ? kick
NMS_SERVER_PASSWORD  --> NMS_SERVER_PASSWORD, (!ok) ? kick
NMS_SERVER_CHAT      --> tc/ec/bc(NMS_CHAT)
NMS_PLAYER_NAME      --> NMS_MAP_NAME
NMS_PLAYER_SETSTATE  --> (state != KI) ? kick : bc(NMS_PLAYER_STATE)
NMS_PLAYER_NATION    --> bc(NMS_PLAYER_NATION)
NMS_PLAYER_TEAM      --> bc(NMS_PLAYER_TEAM)
NMS_PLAYER_COLOR     --> bc(NMS_PLAYER_COLOR)
NMS_MAP_CHECKSUM     --> NMS_MAP_CHECKSUM(OK), (!ok) ? kick
                        : (bc(NMS_PLAYER_NEW), NMS_SERVER_NAME,
                           NMS_PLAYER_LIST, NMS_GGS_CHANGE)
NMS_DEAD_MSG         --> kick
```

> Hinweis: Der Kommentarblock ist teils historisch (er nennt z. B. noch
> `NMS_MAP_NAME`). Die *tatsächlich aktiven* Nachrichten ergeben sich aus der
> Factory in `GameMessage.cpp` und den Klassen in `GameMessages.h`.

---

## 8. Detaillierte Nachrichtenreferenz

Body-Layouts in Reihenfolge. „WP“ = vorangestelltes `player`-Byte aus
`GameMessageWithPlayer`. Alle Mehrbyte-Zahlen im Body sind **Big-Endian**.

### 8.1 Kern

#### `NMS_PING` (S→C) / `NMS_PONG` (C→S)
Beide ohne Body. Der Client beantwortet jedes `NMS_PING` mit `NMS_PONG`, um die
Verbindung zu halten. `PING_RATE = 1 s`, `PING_TIMEOUT = 5 min`.

### 8.2 Server / Lobby

#### `NMS_SERVER_TYPE` (`GameMessage_Server_Type`)
| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `type` | `uint16` (Enum) | `ServerType` |
| `revision` | `LongString` | Git-Revision/Version des Clients |

`ServerType` (`gameTypes/ServerType.h`): `Lobby=0`, `Direct=1`, `Local=2`,
`LAN=3`.

#### `NMS_SERVER_TYPEOK` (`GameMessage_Server_TypeOK`)
| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `err_code` | `uint32` (Enum) | `Ok=0`, `InvalidServerType=1`, `WrongVersion=2` |
| `version` | `String` | Serverversion |

#### `NMS_SERVER_PASSWORD` (`GameMessage_Server_Password`)
| Feld | Typ |
|------|-----|
| `password` | `String` |

C→S enthält das eingegebene Passwort; die S→C-Antwort transportiert im selben
Feld `"true"` oder `"false"`.

#### `NMS_SERVER_NAME` (`GameMessage_Server_Name`)
| Feld | Typ |
|------|-----|
| `name` | `String` |

#### `NMS_SERVER_START` (`GameMessage_Server_Start`)
| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `random_init` | `uint32` | Seed des deterministischen Zufallsgenerators |
| `firstNwf` | `uint32` | erster Network-Frame |
| `cmdDelay` | `uint32` | Befehlsverzögerung (Frames) |

#### `NMS_CHAT` (`GameMessage_Chat`)
| Feld | Typ | Beschreibung |
|------|-----|--------------|
| WP `player` | `uint8` | Absender-Slot |
| `destination` | `uint8` (Enum) | `ChatDestination` |
| `text` | `String` | Nachrichtentext |

`ChatDestination` (`gameTypes/ChatDestination.h`): `System=0`, `All=1`,
`Allies=2`, `Enemies=3`.

#### `NMS_SERVER_ASYNC` (`GameMessage_Server_Async`)
| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `count` | `VarSize` | Anzahl der Checksummen (= Spieleranzahl) |
| `checksums[count]` | je `uint32` | eine Checksumme pro Spieler |

Serialisiert mit `helpers::pushContainer` über einen `std::vector<unsigned>`:
ein `VarSize`-Längenpräfix (LEB128), danach je Element ein `uint32` (Big-Endian).

#### `NMS_COUNTDOWN` (`GameMessage_Countdown`)
| Feld | Typ |
|------|-----|
| `countdown` | `uint32` (verbleibende Sekunden) |

#### `NMS_CANCEL_COUNTDOWN` (`GameMessage_CancelCountdown`)
| Feld | Typ |
|------|-----|
| `error` | `bool` |

### 8.3 Spieler

#### `NMS_PLAYER_ID` (`GameMessage_Player_Id`)
Nur das WP-`player`-Byte: der dem Client zugewiesene Slot.

#### `NMS_PLAYER_NAME` (`GameMessage_Player_Name`)
| Feld | Typ |
|------|-----|
| WP `player` | `uint8` |
| `playername` | `String` |

#### `NMS_PLAYER_PORTRAIT` (`GameMessage_Player_Portrait`)
| Feld | Typ |
|------|-----|
| WP `player` | `uint8` |
| `playerPortraitIndex` | `uint32` |

#### `NMS_PLAYER_LIST` (`GameMessage_Player_List`)
| Feld | Typ |
|------|-----|
| `count` | `uint32` |
| `playerInfos[count]` | je ein `JoinPlayerInfo` |

Aufbau eines `JoinPlayerInfo` (aus `BasePlayerInfo` → `PlayerInfo` →
`JoinPlayerInfo`, `lightData=false`):

| Feld | Typ | Quelle |
|------|-----|--------|
| `ps` | `uint8` (Enum `PlayerState`) | BasePlayerInfo |
| `aiInfo` | serialisiert (Typ + Level) | BasePlayerInfo |
| `name` | `LongString` | BasePlayerInfo |
| `portraitIndex` | `uint32` | BasePlayerInfo (Version ≥ 1) |
| `nation` | `uint8` (Enum) | BasePlayerInfo |
| `color` | `uint32` (RGBA) | BasePlayerInfo |
| `team` | `uint8` (Enum) | BasePlayerInfo |
| `isHost` | `bool` | PlayerInfo |
| `ping` | `uint32` | PlayerInfo |
| `originName` | `LongString` | JoinPlayerInfo |
| `isReady` | `bool` | JoinPlayerInfo |

> `BasePlayerInfo::getCurrentVersion()` = `1` (Version 1 fügte `portraitIndex`
> hinzu). Bei `lightData=true` und unbenutztem Slot werden nur `ps` (und ggf.
> `aiInfo`) übertragen.

#### `NMS_PLAYER_STATE` (`GameMessage_Player_State`)
| Feld | Typ |
|------|-----|
| WP `player` | `uint8` |
| `ps` | `uint8` (Enum `PlayerState`) |
| `aiInfo.level` | `uint8` (Enum) |
| `aiInfo.type` | `uint8` (Enum) |

#### `NMS_PLAYER_NATION` (`GameMessage_Player_Nation`)
| Feld | Typ |
|------|-----|
| WP `player` | `uint8` |
| `nation` | `uint8` (Enum) |

#### `NMS_PLAYER_TEAM` (`GameMessage_Player_Team`)
| Feld | Typ |
|------|-----|
| WP `player` | `uint8` |
| `team` | `uint8` (Enum `Team`) |

#### `NMS_PLAYER_COLOR` (`GameMessage_Player_Color`)
| Feld | Typ |
|------|-----|
| WP `player` | `uint8` |
| `color` | `uint32` |

#### `NMS_PLAYER_KICKED` (`GameMessage_Player_Kicked`)
| Feld | Typ |
|------|-----|
| WP `player` | `uint8` |
| `cause` | `uint8` (Enum `KickReason`) |
| `param` | `uint32` |

#### `NMS_PLAYER_PING` (`GameMessage_Player_Ping`)
| Feld | Typ |
|------|-----|
| WP `player` | `uint8` |
| `ping` | `uint16` |

#### `NMS_PLAYER_NEW` (`GameMessage_Player_New`)
| Feld | Typ |
|------|-----|
| WP `player` | `uint8` |
| `name` | `String` |

#### `NMS_PLAYER_READY` (`GameMessage_Player_Ready`)
| Feld | Typ |
|------|-----|
| WP `player` | `uint8` |
| `ready` | `bool` |

#### `NMS_PLAYER_SWAP` (`GameMessage_Player_Swap`) / `NMS_PLAYER_SWAP_CONFIRM`
| Feld | Typ |
|------|-----|
| WP `player` | `uint8` (erster Slot) |
| `player2` | `uint8` (zweiter Slot) |

### 8.4 Karte

#### `NMS_MAP_INFO` (`GameMessage_Map_Info`)
| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `filename` | `String` | Kartendateiname |
| `mt` | `uint8` (Enum `MapType`) | alte/neue Karte, Savegame … |
| `mapLen` | `uint32` | unkomprimierte Kartengröße |
| `mapCompressedLen` | `uint32` | komprimierte Kartengröße |
| `luaLen` | `uint32` | unkomprimierte Lua-Größe |
| `luaCompressedLen` | `uint32` | komprimierte Lua-Größe |

#### `NMS_MAP_REQUEST` (`GameMessage_MapRequest`)
| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `requestInfo` | `bool` | `true` = nur Info, `false` = Download starten |

#### `NMS_MAP_DATA` (`GameMessage_Map_Data`)
| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `isMapData` | `bool` | `true` = Karte, `false` = Lua |
| `offset` | `uint32` | Offset im Zielpuffer |
| `length` | `uint32` | Länge des Chunks |
| `data` | `length` Byte | (bzip2-komprimierte) Rohdaten |

#### `NMS_MAP_CHECKSUM` (`GameMessage_Map_Checksum`)
| Feld | Typ |
|------|-----|
| `mapChecksum` | `uint32` |
| `luaChecksum` | `uint32` |

#### `NMS_MAP_CHECKSUMOK` (`GameMessage_Map_ChecksumOK`)
| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `correct` | `bool` | Checksumme akzeptiert? |
| `retryAllowed` | `bool` | erneuter Versuch erlaubt? |

### 8.5 In-Game

#### `NMS_SERVER_NWF_DONE` (`GameMessage_Server_NWFDone`)
| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `gf` | `uint32` | aktueller Game-Frame |
| `gf_length` | `uint32` | Frame-Länge in ms |
| `nextNWF` | `uint32` | nächster Network-Frame |

Signalisiert den Abschluss eines Network-Frames; treibt den Lockstep voran.

#### `NMS_GAMECOMMANDS` (`GameMessage_GameCommand`)
| Feld | Typ |
|------|-----|
| WP `player` | `uint8` |
| `cmds` | `PlayerGameCommands` |

`PlayerGameCommands` (`PlayerGameCommands.cpp`):

| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `checksum` | `AsyncChecksum` | Spielzustands-Checksumme **vor** Ausführung |
| `gcs.size()` | `uint32` | Anzahl der Spielbefehle |
| `gcs[…]` | je ein `GameCommand` | serialisierte Einzelbefehle |

`AsyncChecksum` (`AsyncChecksum.cpp`) – fünf `uint32` in dieser Reihenfolge:

| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `randChecksum` | `uint32` | Checksumme des Zufallsgenerators |
| `objCt` | `uint32` | Anzahl Spielobjekte |
| `objIdCt` | `uint32` | Objekt-ID-Zähler |
| `eventCt` | `uint32` | Anzahl aktiver Events |
| `evInstanceCt` | `uint32` | Event-Instanz-Zähler |

> Jeder Client sendet pro Network-Frame ein `NMS_GAMECOMMANDS` (auch leer). Die
> mitgesandte `AsyncChecksum` beschreibt den Spielzustand **vor** Anwendung der
> Befehle. Stimmen die Checksummen der Spieler nicht überein, erkennt der Server
> eine **Desynchronisation** (Async) und verteilt `NMS_SERVER_ASYNC`.

#### `NMS_PAUSE` (`GameMessage_Pause`)
| Feld | Typ |
|------|-----|
| `paused` | `bool` |

#### `NMS_SKIP_TO_GF` (`GameMessage_SkipToGF`)
| Feld | Typ |
|------|-----|
| `targetGF` | `uint32` |

#### `NMS_SERVER_SPEED` (`GameMessage_Speed`)
| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `gf_length` | `uint32` | neue Frame-Länge in ms |

### 8.6 Sonstiges

#### `NMS_GGS_CHANGE` (`GameMessage_GGSChange`)
| Feld | Typ |
|------|-----|
| `ggs` | `GlobalGameSettings` (eigene Serialisierung) |

#### `NMS_REMOVE_LUA` (`GameMessage_RemoveLua`)
Ohne Body.

#### `NMS_GET_ASYNC_LOG` (`GameMessage_GetAsyncLog`)
Ohne Body. Server fordert vom Client das Async-Log an.

#### `NMS_ASYNC_LOG` (`GameMessage_AsyncLog`)
| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `addData` | `String` | Zusatzdaten |
| `entries.size()` | `uint32` | Anzahl `RandomEntry` |
| `entries[…]` | je ein `RandomEntry` | Einträge des Zufalls-Logs |
| `last` | `bool` | letzte Teil-Nachricht? |

Dient der Fehlerdiagnose nach einer Desynchronisation: Clients schicken ihr
Zufalls-Log gestückelt zurück.

---

## 9. In-Game-Phase: Deterministischer Lockstep

RTTR synchronisiert nicht den vollständigen Spielzustand, sondern nur die
**Eingaben** (Spielbefehle). Jeder Client führt dieselbe deterministische
Simulation aus:

1. Der Server taktet die Partie in **Network Frames (NWF)**. Mit
   `NMS_SERVER_NWF_DONE` schließt er einen Frame ab und nennt den nächsten NWF.
2. Jeder Client sendet pro NWF ein `NMS_GAMECOMMANDS` mit seinen Befehlen für
   einen um `cmdDelay` Frames in der Zukunft liegenden Frame – plus seiner
   `AsyncChecksum` des aktuellen Zustands.
3. Der Server sammelt die Befehle aller Spieler und verteilt sie, sodass alle
   Clients sie im selben Frame ausführen.
4. **Async-Erkennung:** Weichen die Checksummen ab, ist die Simulation
   desynchron. Der Server sendet `NMS_SERVER_ASYNC` (alle Checksummen) und kann
   per `NMS_GET_ASYNC_LOG` / `NMS_ASYNC_LOG` Diagnosedaten einsammeln.

> Konsequenz für externe Clients/Bots: Ohne vollständige, bit-genaue Simulation
> kann ein Client keine gültige `AsyncChecksum` liefern. Eine Null- oder
> Fake-Checksumme führt zur Async-Erkennung und damit zum Kick (`KickReason::Async`).

---

## 10. Konstanten und Enums

### Kick-Gründe (`KickReason`, `GameProtocol.h`)

| Wert | Name | Bedeutung |
|-----:|------|-----------|
| 0 | `NoCause` | manuell vom Server entfernt |
| 1 | `ConnectionLost` | Verbindung verloren |
| 2 | `InvalidMsg` | ungültige Nachricht (evtl. Cheat/Async) |
| 3 | `IncompleteMsg` | zu wenig gesendet |
| 4 | `PingTimeout` | Ping-Timeout |
| 5 | `WrongPassword` | falsches Passwort |
| 6 | `WrongChecksum` | falsche Checksumme |
| 7 | `Async` | Desynchronisation |

### Zeit- und Größenkonstanten (`GameProtocol.h`, in Sekunden)

| Konstante | Wert | Bedeutung |
|-----------|------|-----------|
| `CONNECT_TIMEOUT` | 120 | Timeout für verbindende Spieler |
| `LAG_TIMEOUT` | 300 | Timeout für laggende Spieler |
| `PING_RATE` | 1 | Ping-Intervall |
| `PING_TIMEOUT` | 300 | maximale Ping-Antwortzeit |
| `LOAD_TIMEOUT` | 600 | maximale Ladezeit der Karte |
| `MAP_PART_SIZE` | 512 (Byte) | Größe eines Karten-Chunks |

### `ServerType` (`gameTypes/ServerType.h`)
`Lobby=0`, `Direct=1`, `Local=2`, `LAN=3`

### `ChatDestination` (`gameTypes/ChatDestination.h`)
`System=0`, `All=1`, `Allies=2`, `Enemies=3`

---

## 11. Spielbefehle (`GameCommand`) im Detail

Jedes `NMS_GAMECOMMANDS` enthält ein `PlayerGameCommands`-Bündel mit `n`
Einzelbefehlen. Jeder Befehl beginnt mit einem **`GCType`-Byte** (`uint8`),
gefolgt von typ-spezifischen Feldern (`GameCommand.cpp`).

### 11.1 Versionierung der Befehlsdaten

Die Spielbefehle werden über einen `gc::Deserializer` (abgeleitet von
`s25util::VersionedDeserializer`) gelesen. Die **aktuelle Datenversion ist 2**
(`gc::Deserializer::getCurrentVersion()`):

* Version 1: Wein-Addon → 3 zusätzliche Werte in der Warenverteilung.
* Version 2: Leder-Addon → zusätzliche Werte in Verteilung, Transport,
  Baureihenfolge und Inventar­einstellungen.

Ältere Versionen werden beim Einlesen kompatibel hochgemappt (relevant beim
Laden alter Savegames; im Live-Netzwerkspiel gilt stets die aktuelle Version).

### 11.2 Basistypen für Befehle

| Hilfstyp | Wire-Format |
|----------|-------------|
| `GCType` | `uint8` (Befehlskennung, siehe Tabelle) |
| `MapPoint` | 2 × `uint16` (Big-Endian): `x`, dann `y` |
| `Direction` | `uint8` (Enum: `West=0`, `NorthWest=1`, `NorthEast=2`, `East=3`, `SouthEast=4`, `SouthWest=5`) |
| `Container<T>` resizable (`std::vector`) | `VarSize` Anzahl + Elemente (`helpers::pushContainer`) |
| `Container<T>` fix (`std::array`, `EnumArray`) | **kein** Präfix, feste Elementzahl direkt |
| `boost_variant2<GoodType, Job>` | `bool isJob` + `uint8` Enum-Wert |

`GCType`-Enumeration (`GameCommand.h`) in Reihenfolge ihres Wertes:

```
0  SetFlag                 12 CallScout*             24 ExpeditionCommand
1  DestroyFlag             13 Attack                 25 SeaAttack
2  BuildRoad               14 SetCoinsAllowed        26 StartStopExplorationExpedition
3  DestroyRoad             15 SetProductionEnabled   27 Trade
4  ChangeDistribution      16 SetInventorySetting    28 Surrender
5  ChangeBuildOrder        17 SetAllInventorySettings 29 CheatArmageddon
6  SetBuildingsite         18 ChangeReserve          30 DestroyAll
7  DestroyBuilding         19 SuggestPact            31 UpgradeRoad
8  ChangeTransport         20 AcceptPact             32 SetTroopLimit
9  ChangeMilitary          21 CancelPact             33 NotifyAlliesOfLocation
10 ChangeTools             22 SetShipyardMode        34 SetTempleProductionMode
11 CallSpecialist          23 StartStopExpedition    35 SetArmorAllowed
```

> \* `CallScout` ist im Enum reserviert, hat aber im aktuellen
> `GameCommand::Deserialize`-Switch keinen eigenen Zweig (Späher werden über
> `CallSpecialist` mit dem passenden `Job` gerufen).

### 11.3 Befehls-Layouts

Reihenfolge: zuerst immer `GCType` (1 Byte). Die Spalte „Body nach GCType“
listet die weiteren Felder. „pt“ = `MapPoint` (4 Byte).

| Befehl | Body nach `GCType` |
|--------|--------------------|
| `SetFlag` | `pt` |
| `DestroyFlag` | `pt` |
| `BuildRoad` | `pt`, `bool boat_road`, `uint32 len`, `len × uint8 Direction` |
| `DestroyRoad` | `pt`, `uint8 start_dir` |
| `UpgradeRoad` | `pt`, `uint8 start_dir` |
| `ChangeDistribution` | `29 × uint8` (`Distributions`, kein Präfix) |
| `ChangeBuildOrder` | `bool useCustomBuildOrder`, `38 × uint8 BuildingType` (`BuildOrders`) |
| `SetBuildingsite` | `pt`, `uint8 BuildingType` |
| `DestroyBuilding` | `pt` |
| `ChangeTransport` | `15 × uint8` (`TransportOrders`, kein Präfix) |
| `ChangeMilitary` | `8 × uint8` (`MilitarySettings`, kein Präfix) |
| `ChangeTools` | `12 × uint8` (`ToolSettings`) + `12 × int8` (`orders`), je kein Präfix |
| `CallSpecialist` | `pt`, `uint8 Job` |
| `Attack` | `pt`, `uint32 soldiers_count`, `bool strong_soldiers` |
| `SeaAttack` | `pt`, `uint32 soldiers_count`, `bool strong_soldiers` |
| `SetCoinsAllowed` | `pt`, `bool enabled` |
| `SetArmorAllowed` | `pt`, `bool enabled` |
| `SetProductionEnabled` | `pt`, `bool enabled` |
| `SetInventorySetting` | `pt`, `bool isJob`, `uint8 Job\|GoodType`, `uint8 InventorySetting` |
| `SetAllInventorySettings` | `pt`, `bool isJob`, `M × uint8 InventorySetting` |
| `ChangeReserve` | `pt`, `uint8 rank`, `uint32 count` |
| `SetTroopLimit` | `pt`, `uint8 rank`, `uint32 count` |
| `SuggestPact` | `uint8 targetPlayer`, `uint8 PactType`, `uint32 duration` |
| `AcceptPact` | `uint32 id`, `uint8 PactType`, `uint8 fromPlayer` |
| `CancelPact` | `uint8 PactType`, `uint8 otherPlayer` |
| `SetShipyardMode` | `pt`, `bool buildShips` |
| `SetTempleProductionMode` | `pt`, `uint8 ProductionMode` |
| `StartStopExpedition` | `pt`, `bool start` |
| `StartStopExplorationExpedition` | `pt`, `bool start` |
| `ExpeditionCommand` | `uint8 Action`, `uint32 ship_id` |
| `Trade` | `pt`, `bool isJob`, `uint8 Job\|GoodType`, `uint32 count` |
| `Surrender` | – (leer) |
| `CheatArmageddon` | – (leer) |
| `DestroyAll` | – (leer) |
| `NotifyAlliesOfLocation` | `pt` |

> **`Container<T>`** wird mit `helpers::pushContainer` kodiert: ein `uint32` mit
> der Elementanzahl, danach die Elemente. Bei festen `EnumArray`-Containern
> (z. B. `MilitarySettings`, `ToolSettings`) entspricht die Anzahl der Zahl der
> Enum-Werte.

`ExpeditionCommand::Action` (`uint8`): `FoundColony=0`, `CancelExpedition=1`,
`North=2`, `NorthEast=3`, `SouthEast=4`, `South=5`, `SouthWest=6`, `NorthWest=7`.

### 11.4 Einstellungs-Container im Detail

Die Einstellungs-Befehle (`ChangeDistribution`, `ChangeBuildOrder`,
`ChangeTransport`, `ChangeMilitary`, `ChangeTools`) übertragen feste
`std::array`/`EnumArray`-Container (`gameTypes/SettingsTypes.h`). Da diese eine
**konstante Länge** haben, schreibt `helpers::pushContainer` **kein**
Längenpräfix – es folgt die exakte Anzahl `uint8`-Werte (bei 1-Byte-Elementen
als Rohbytes via `PushRawData`).

| Container | Typ | Elemente | Element-Typ | Bedeutung |
|-----------|-----|---------:|-------------|-----------|
| `Distributions` | `array<uint8, 29>` | 29 | `uint8` (0–100 %) | Prozentanteil, den ein Gebäude von einer Ware erhält; geordnet nach `distributionMap` (nach `GoodType`) |
| `BuildOrders` | `array<BuildingType, 38>` | 38 | `uint8` (`BuildingType`) | Bau-Reihenfolge nach Priorität (alle Gebäude außer HQ und dem ungenutzten `Nothing9`) |
| `TransportOrders` | `array<uint8, 15>` | 15 | `uint8` | Transportpriorität → Standardpriorität der Warengruppe (15 Transport-Slots) |
| `MilitarySettings` | `array<uint8, 8>` | 8 | `uint8` | 8 Militär-Schieberegler (siehe unten) |
| `ToolSettings` | `EnumArray<uint8, Tool>` | 12 | `uint8` | gewünschte Produktionsmenge je Werkzeug (Reihenfolge = `Tool`-Enum) |

> `ChangeBuildOrder` nutzt **kein** `pushContainer`, sondern serialisiert
> manuell: zuerst `bool useCustomBuildOrder`, dann die 38 `BuildingType`-Werte
> einzeln als `uint8`.
>
> `ChangeTools` hängt nach den 12 `ToolSettings`-Bytes noch 12
> **`int8`**-Werte (`orders`) an – die gewünschten Bestelländerungen (Deltas)
> pro Werkzeug.

**Bedeutung der 8 `MilitarySettings`-Schieberegler** (`SettingsTypes.h`):

| Index | Bedeutung |
|------:|-----------|
| 0 | Rekrutierungsverhältnis (Anteil an maximal möglichen Rekruten) |
| 1 | Verteidigerstärke (Verhältnis zum maximal verfügbaren Rang) |
| 2 | Aktive Verteidiger – Wahrscheinlichkeit, dass einer das Gebäude verlässt |
| 3 | Verhältnis eingesetzter zu verfügbarer Angreifer |
| 4 | Truppenbesetzung Inland |
| 5 | Truppenbesetzung mittlere Region |
| 6 | Truppenbesetzung Hafenplätze |
| 7 | Truppenbesetzung Grenzregionen |

> **Addon-Versionierung (`gc::Deserializer`, Version 2):** Beim Einlesen
> *älterer* Daten (z. B. Savegames vor Wein-/Leder-Addon) werden fehlende
> Einträge ergänzt bzw. übersprungen (`ChangeDistribution`, `ChangeTransport`,
> `ChangeBuildOrder`, `SetAllInventorySettings`). Im Live-Netzwerkspiel gilt
> stets die volle aktuelle Elementzahl.

---

## 12. `GlobalGameSettings` (GGS) im Detail

Body von `NMS_GGS_CHANGE` (`GlobalGameSettings::Serialize`):

| Reihenfolge | Feld | Typ | Bedeutung |
|------------:|------|-----|-----------|
| 1 | `speed` | `uint8` (Enum) | Spielgeschwindigkeit |
| 2 | `objective` | `uint8` (Enum) | Spielziel |
| 3 | `startWares` | `uint8` (Enum) | Startwaren |
| 4 | `lockedTeams` | `bool` | feste Teams |
| 5 | `exploration` | `uint8` (Enum) | Aufklärung/Sicht |
| 6 | `teamView` | `bool` | gemeinsame Teamsicht |
| 7 | `randomStartPosition` | `bool` | zufällige Startpositionen |
| 8 | `addons.size()` | `uint32` | Anzahl Addons |
| 9 | je Addon | `uint32 id` + `uint32 status` | Addon-Konfiguration |

### Enum-Werte

* **`GameSpeed`** (`uint8`): `VerySlow=0`, `Slow=1`, `Normal=2`, `Fast=3`,
  `VeryFast=4`.
* **`GameObjective`** (`uint8`): `None=0`, `Conquer3_4=1`, `TotalDomination=2`,
  `EconomyMode=3`, `Tournament1…5 = 4…8`.
* **`StartWares`** (`uint8`): `VLow=0`, `Low=1`, `Normal=2`, `ALot=3`.
* **`Exploration`** (`uint8`): `Disabled=0`, `Classic=1`, `FogOfWar=2`,
  `FogOfWarExplored=3`.

### Addons

Nach den Pauschaleinstellungen folgt eine Liste von Addons – je Eintrag ein
`uint32`-Bezeichner (`AddonId`) und ein `uint32`-Status (der gewählte
Optionswert; `0` = Standard). Die Reihenfolge richtet sich nach der intern
**alphabetisch nach Addon-Name sortierten** Registrierung
(`GlobalGameSettings::registerAddon`), nicht nach numerischer ID. Beim Einlesen
werden zunächst alle Addons auf ihren Standardwert zurückgesetzt
(`resetAddons`), dann werden die übertragenen `id → status`-Paare angewendet;
nicht enthaltene Addons behalten ihren Standard.

---

## 13. Enum-Referenz (Anhang)

Alle hier genutzten Enums sind – sofern nicht anders vermerkt – als **`uint8`**
serialisiert (über `helpers::pushEnum<uint8_t>`). Die numerischen Werte
entsprechen der Deklarationsreihenfolge im jeweiligen Header und sind **Teil des
Wire-Formats** – eine Umsortierung würde die Kompatibilität brechen.

### 13.1 `ServerType` (`gameTypes/ServerType.h`) — als `uint16`

| Wert | Name |
|-----:|------|
| 0 | `Lobby` |
| 1 | `Direct` |
| 2 | `Local` |
| 3 | `LAN` |

### 13.2 `GameMessage_Server_TypeOK::StatusCode` — als `uint32`

| Wert | Name |
|-----:|------|
| 0 | `Ok` |
| 1 | `InvalidServerType` |
| 2 | `WrongVersion` |

### 13.3 `KickReason` (`GameProtocol.h`)

| Wert | Name | Bedeutung |
|-----:|------|-----------|
| 0 | `NoCause` | ohne Grund |
| 1 | `ConnectionLost` | Verbindung verloren |
| 2 | `InvalidMsg` | ungültige Nachricht |
| 3 | `IncompleteMsg` | zu wenig gesendet |
| 4 | `PingTimeout` | Ping-Timeout |
| 5 | `WrongPassword` | falsches Passwort |
| 6 | `WrongChecksum` | falsche Checksumme |
| 7 | `Async` | Desynchronisation |

### 13.4 `ChatDestination` (`gameTypes/ChatDestination.h`)

| Wert | Name |
|-----:|------|
| 0 | `System` |
| 1 | `All` |
| 2 | `Allies` |
| 3 | `Enemies` |

### 13.5 `PlayerState` (`gameTypes/PlayerState.h`)

| Wert | Name | Bedeutung |
|-----:|------|-----------|
| 0 | `Free` | freier Slot |
| 1 | `Occupied` | menschlicher Spieler |
| 2 | `Locked` | gesperrter Slot |
| 3 | `AI` | KI-Spieler |

### 13.6 `AI::Type` / `AI::Level` (`gameTypes/AIInfo.h`)

`AI::Info` serialisiert (`Info::serialize`) **`type`, dann `level`** (je `uint8`).

| `AI::Type` | Wert | | `AI::Level` | Wert |
|------------|-----:|---|-------------|-----:|
| `Dummy` | 0 | | `Easy` | 0 |
| `Default` | 1 | | `Medium` | 1 |
| | | | `Hard` | 2 |

> Hinweis: In `NMS_PLAYER_STATE` (`GameMessage_Player_State`) werden die Felder
> abweichend in der Reihenfolge **`level`, dann `type`** übertragen – siehe
> [Abschnitt 8.3](#nms_player_state-gamemessage_player_state).

### 13.7 `Nation` (`gameTypes/Nation.h`)

| Wert | Name |
|-----:|------|
| 0 | `Africans` |
| 1 | `Japanese` |
| 2 | `Romans` |
| 3 | `Vikings` |
| 4 | `Babylonians` |

### 13.8 `Team` (`gameTypes/TeamTypes.h`)

| Wert | Name | Bedeutung |
|-----:|------|-----------|
| 0 | `None` | kein Team |
| 1 | `Random` | zufälliges Team |
| 2 | `Team1` | Team 1 |
| 3 | `Team2` | Team 2 |
| 4 | `Team3` | Team 3 |
| 5 | `Team4` | Team 4 |
| 6 | `Random1To2` | zufällig in Team 1–2 |
| 7 | `Random1To3` | zufällig in Team 1–3 |
| 8 | `Random1To4` | zufällig in Team 1–4 |

### 13.9 `MapType` (`gameTypes/MapType.h`)

| Wert | Name |
|-----:|------|
| 0 | `OldMap` |
| 1 | `Savegame` |

### 13.10 `Direction` (`gameTypes/Direction.h`)

6 Richtungen pro Knoten (Hexgitter):

| Wert | Name |
|-----:|------|
| 0 | `West` |
| 1 | `NorthWest` |
| 2 | `NorthEast` |
| 3 | `East` |
| 4 | `SouthEast` |
| 5 | `SouthWest` |

### 13.11 `PactType` (`gameTypes/PactTypes.h`)

| Wert | Name |
|-----:|------|
| 0 | `TreatyOfAlliance` |
| 1 | `NonAgressionPact` |

`DURATION_INFINITE = 0xFFFFFFFF` (unbefristete Vertragsdauer).

### 13.12 `ProductionMode` (`gameTypes/TempleProductionMode.h`)

| Wert | Name | Bedeutung |
|-----:|------|-----------|
| 0 | `Default` | 25 % Gold, Eisenerz, Kohle, Stein |
| 1 | `IronOre` | Eisenerz |
| 2 | `Coal` | Kohle |
| 3 | `Stone` | Stein |

### 13.13 `InventorySetting` (`gameTypes/InventorySetting.h`)

Wird als **`uint8`-Bitfeld** übertragen. Die Bits entsprechen
`EInventorySetting`:

| Bit | `EInventorySetting` | Wert des Bitfelds |
|----:|---------------------|------------------:|
| 0 | `Stop` | `0x01` |
| 1 | `Send` | `0x02` |
| 2 | `Collect` | `0x04` |

Gültige Kombinationen (`MakeValid`): `Stop` (1), `Send` (2), `Collect` (4) oder
`Stop|Send` (3). `Collect` schließt die anderen Flags aus; ungültige Zustände
werden zu `0` normalisiert.

### 13.14 `BuildingType` (`gameTypes/BuildingType.h`)

| Wert | Name | | Wert | Name | | Wert | Name |
|-----:|------|---|-----:|------|---|-----:|------|
| 0 | `Headquarters` | | 14 | `LookoutTower` | | 28 | `PigFarm` |
| 1 | `Barracks` | | 15 | `LeatherWorks` | | 29 | `Storehouse` |
| 2 | `Guardhouse` | | 16 | `Catapult` | | 30 | `Nothing9` (ungenutzt) |
| 3 | `Skinner` | | 17 | `Woodcutter` | | 31 | `Mill` |
| 4 | `Watchtower` | | 18 | `Fishery` | | 32 | `Bakery` |
| 5 | `Vineyard` | | 19 | `Quarry` | | 33 | `Sawmill` |
| 6 | `Winery` | | 20 | `Forester` | | 34 | `Mint` |
| 7 | `Temple` | | 21 | `Slaughterhouse` | | 35 | `Well` |
| 8 | `Tannery` | | 22 | `Hunter` | | 36 | `Shipyard` |
| 9 | `Fortress` | | 23 | `Brewery` | | 37 | `Farm` |
| 10 | `GraniteMine` | | 24 | `Armory` | | 38 | `DonkeyBreeder` |
| 11 | `CoalMine` | | 25 | `Metalworks` | | 39 | `HarborBuilding` |
| 12 | `IronMine` | | 26 | `Ironsmelter` | | | |
| 13 | `GoldMine` | | 27 | `Charburner` | | | |

### 13.15 `Job` (`gameTypes/JobTypes.h`)

| Wert | Name | | Wert | Name | | Wert | Name |
|-----:|------|---|-----:|------|---|-----:|------|
| 0 | `Helper` | | 13 | `PigBreeder` | | 26 | `Geologist` |
| 1 | `Woodcutter` | | 14 | `DonkeyBreeder` | | 27 | `Shipwright` |
| 2 | `Fisher` | | 15 | `IronFounder` | | 28 | `Scout` |
| 3 | `Forester` | | 16 | `Minter` | | 29 | `PackDonkey` |
| 4 | `Carpenter` | | 17 | `Metalworker` | | 30 | `BoatCarrier` |
| 5 | `Stonemason` | | 18 | `Armorer` | | 31 | `CharBurner` |
| 6 | `Hunter` | | 19 | `Builder` | | 32 | `Winegrower` |
| 7 | `Farmer` | | 20 | `Planer` | | 33 | `Vintner` |
| 8 | `Miller` | | 21 | `Private` | | 34 | `TempleServant` |
| 9 | `Baker` | | 22 | `PrivateFirstClass` | | 35 | `Skinner` |
| 10 | `Butcher` | | 23 | `Sergeant` | | 36 | `Tanner` |
| 11 | `Miner` | | 24 | `Officer` | | 37 | `LeatherWorker` |
| 12 | `Brewer` | | 25 | `General` | | | |

> Soldatenränge: `Private (21)` … `General (25)`, schwächster zuerst.

### 13.16 `GoodType` (`gameTypes/GoodTypes.h`)

| Wert | Name | | Wert | Name | | Wert | Name |
|-----:|------|---|-----:|------|---|-----:|------|
| 0 | `Beer` | | 14 | `Bow` | | 28 | `Coins` |
| 1 | `Tongs` | | 15 | `Boat` | | 29 | `Gold` |
| 2 | `Hammer` | | 16 | `Sword` | | 30 | `IronOre` |
| 3 | `Axe` | | 17 | `Iron` | | 31 | `Coal` |
| 4 | `Saw` | | 18 | `Flour` | | 32 | `Meat` |
| 5 | `PickAxe` | | 19 | `Fish` | | 33 | `Ham` |
| 6 | `Shovel` | | 20 | `Bread` | | 34 | `ShieldJapanese` |
| 7 | `Crucible` | | 21 | `ShieldRomans` | | 35 | `Grapes` |
| 8 | `RodAndLine` | | 22 | `Wood` | | 36 | `Wine` |
| 9 | `Scythe` | | 23 | `Boards` | | 37 | `Skins` |
| 10 | `WaterEmpty` | | 24 | `Stones` | | 38 | `Leather` |
| 11 | `Water` | | 25 | `ShieldVikings` | | 39 | `Armor` |
| 12 | `Cleaver` | | 26 | `ShieldAfricans` | | 40 | `Nothing` (kein Gut) |
| 13 | `Rollingpin` | | 27 | `Grain` | | | |

### 13.17 `Tool` (`gameTypes/GoodTypes.h`)

Reihenfolge der `orders`/`ToolSettings` in `ChangeTools`:

| Wert | Name | | Wert | Name |
|-----:|------|---|-----:|------|
| 0 | `Tongs` | | 6 | `Crucible` |
| 1 | `Hammer` | | 7 | `RodAndLine` |
| 2 | `Axe` | | 8 | `Scythe` |
| 3 | `Saw` | | 9 | `Cleaver` |
| 4 | `PickAxe` | | 10 | `Rollingpin` |
| 5 | `Shovel` | | 11 | `Bow` |

### 13.18 `ExpeditionCommand::Action` (`GameCommands.h`)

| Wert | Name |
|-----:|------|
| 0 | `FoundColony` |
| 1 | `CancelExpedition` |
| 2 | `North` |
| 3 | `NorthEast` |
| 4 | `SouthEast` |
| 5 | `South` |
| 6 | `SouthWest` |
| 7 | `NorthWest` |

### 13.19 GGS-Enums (`gameTypes/GameSettingTypes.h`)

| `GameSpeed` | Wert | | `GameObjective` | Wert |
|-------------|-----:|---|-----------------|-----:|
| `VerySlow` | 0 | | `None` | 0 |
| `Slow` | 1 | | `Conquer3_4` | 1 |
| `Normal` | 2 | | `TotalDomination` | 2 |
| `Fast` | 3 | | `EconomyMode` | 3 |
| `VeryFast` | 4 | | `Tournament1`…`Tournament5` | 4…8 |

| `StartWares` | Wert | | `Exploration` | Wert |
|--------------|-----:|---|---------------|-----:|
| `VLow` | 0 | | `Disabled` | 0 |
| `Low` | 1 | | `Classic` | 1 |
| `Normal` | 2 | | `FogOfWar` | 2 |
| `ALot` | 3 | | `FogOfWarExplored` | 3 |

---

## 14. Zusammenfassung der wichtigsten Punkte

* **Eine TCP-Verbindung**, nachrichtenbasiert; Standardport `3665`.
* **Header:** `uint16 msgId` + `int32 msgLen`, **Little-Endian**, 6 Byte fix.
* **Body:** `Serializer`-kodiert, **Big-Endian**; Strings entweder mit
  LEB128-Länge (`PushString`) oder `uint32`-Länge (`PushLongString`).
* **Handshake-Reihenfolge ist bindend:** Versions-/Passwortprüfung →
  **Karten-Handshake (inkl. Checksumme)** → erst danach spielerbezogene
  Nachrichten → Bereitschaft → Start.
* **In-Game** läuft als deterministischer Lockstep: pro Network-Frame
  Spielbefehle + `AsyncChecksum`; Abweichungen lösen Async-Behandlung aus.
```

