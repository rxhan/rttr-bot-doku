// MatchRunner – headless 1v1-Partie AdvancedAIPlayer vs. AIPlayerJH mit
// detaillierten Metriken. Lauf-Schleife gespiegelt von
// tests/s25Main/integration/testAI.cpp (FetchGameCommands -> 5 GF -> Execute).
//
// Ausgabe: eine JSON-Zeile mit verschachtelten "adv"/"opp"-Statistiken, die der
// Optimierer (optimize.py) und die Auswertung (evaluate.py) auslesen.
//
// Steuerung über Umgebungsvariablen:
//   RTTR_AI_PARAMS   Pfad zur Parameterdatei der KI (AIParams)
//   RTTR_MATCH_SIDE  0|1   – welcher Spieler die AdvancedAI ist (Default 0)
//   RTTR_MATCH_MAXGF max. Game-Frames (Default 25000)
//
// WELT-HINWEIS: Es wird die Test-Fixture CreateEmptyWorld genutzt (flaches
// Bauland + HQs + Startwaren) – dieselbe Grundlage wie RTTRs eigene KI-Tests.
// Damit werden v.a. Expansion/Militär/Platzierung unter *gleichen* Bedingungen
// verglichen. Für volles Wirtschafts-Tuning eine echte Karte laden bzw.
// Ressourcen ergänzen (siehe harness/TUNING_LOOP.md, Abschnitt "Echte Karten").
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "ai/advai/AdvancedAIPlayer.h"

#include "GameCommand.h"
#include "GamePlayer.h"
#include "ai/AIPlayer.h"
#include "BuildingRegister.h"
#include "buildings/nobHQ.h"
#include "factories/AIFactory.h"
#include "world/GameWorld.h"
#include "gameData/BuildingProperties.h"
#include "gameTypes/AIInfo.h"
#include "gameTypes/GoodTypes.h"
#include "gameTypes/Inventory.h"
#include "gameTypes/JobTypes.h"

#include "worldFixtures/CreateEmptyWorld.h"
#include "worldFixtures/WorldFixture.h"

#include <cstdio>
#include <cstdlib>
#include <memory>
#include <vector>

namespace {
unsigned envU(const char* name, unsigned def)
{
    const char* v = std::getenv(name);
    if(!v)
        return def;
    try
    {
        return static_cast<unsigned>(std::stoul(v));
    } catch(...)
    {
        return def;
    }
}

std::unique_ptr<AIPlayer> makeAI(bool advanced, unsigned char pid, const GameWorldBase& world)
{
    if(advanced)
        return std::make_unique<advai::AdvancedAIPlayer>(pid, world, AI::Level::Hard);
    return AIFactory::Create(AI::Info(AI::Type::Default, AI::Level::Hard), pid, world);
}

struct Stats
{
    int defeated = 0, hqAlive = 0;
    unsigned mil = 0, econ = 0, stores = 0, soldiers = 0;
    unsigned boards = 0, stones = 0, wood = 0, iron = 0, coal = 0, tools = 0, food = 0;
};

Stats gather(const GamePlayer& p)
{
    Stats s;
    s.defeated = p.IsDefeated() ? 1 : 0;
    s.hqAlive = (p.GetHQ() != nullptr) ? 1 : 0;

    const BuildingRegister& br = p.GetBuildingRegister();
    s.mil = static_cast<unsigned>(br.GetMilitaryBuildings().size());
    s.stores = static_cast<unsigned>(br.GetStorehouses().size());
    for(unsigned i = 0; i < 40; ++i)
    {
        const BuildingType bt = BuildingType(i);
        if(BuildingProperties::IsMilitary(bt) || BuildingProperties::IsWareHouse(bt))
            continue; // Militär/Lager/HQ/Hafen separat bzw. nicht als "Wirtschaft"
        s.econ += static_cast<unsigned>(br.GetBuildings(bt).size());
    }

    const Inventory& inv = p.GetInventory();
    s.soldiers = static_cast<unsigned>(inv[Job::Private] + inv[Job::PrivateFirstClass] + inv[Job::Sergeant]
                                       + inv[Job::Officer] + inv[Job::General]);
    s.boards = inv[GoodType::Boards];
    s.stones = inv[GoodType::Stones];
    s.wood = inv[GoodType::Wood];
    s.iron = inv[GoodType::Iron];
    s.coal = inv[GoodType::Coal];
    s.tools = inv[GoodType::Hammer];
    s.food = inv[GoodType::Fish] + inv[GoodType::Meat] + inv[GoodType::Bread];
    return s;
}

void printStats(const char* key, const Stats& s, bool comma)
{
    std::printf("\"%s\":{\"defeated\":%d,\"hq\":%d,\"mil\":%u,\"econ\":%u,\"stores\":%u,"
                "\"soldiers\":%u,\"boards\":%u,\"stones\":%u,\"wood\":%u,\"iron\":%u,"
                "\"coal\":%u,\"tools\":%u,\"food\":%u}%s",
                key, s.defeated, s.hqAlive, s.mil, s.econ, s.stores, s.soldiers, s.boards, s.stones, s.wood, s.iron,
                s.coal, s.tools, s.food, comma ? "," : "");
}
} // namespace

int main()
{
    const unsigned side = envU("RTTR_MATCH_SIDE", 0) ? 1u : 0u;
    const unsigned maxGF = envU("RTTR_MATCH_MAXGF", 25000);

    WorldFixture<CreateEmptyWorld, 2, 40, 40> f;
    GameWorld& world = f.world;
    auto& em = f.em;

    std::unique_ptr<AIPlayer> ai0 = makeAI(side == 0, 0, world);
    std::unique_ptr<AIPlayer> ai1 = makeAI(side == 1, 1, world);

    unsigned endGF = 0;
    for(unsigned gf = 0; gf < maxGF;)
    {
        std::vector<gc::GameCommandPtr> gcs0 = ai0->FetchGameCommands();
        std::vector<gc::GameCommandPtr> gcs1 = ai1->FetchGameCommands();
        for(unsigned i = 0; i < 5 && gf < maxGF; ++i, ++gf)
        {
            em.ExecuteNextGF();
            ai0->RunGF(em.GetCurrentGF(), i == 0);
            ai1->RunGF(em.GetCurrentGF(), i == 0);
        }
        for(auto& gc : gcs0)
            gc->Execute(world, 0);
        for(auto& gc : gcs1)
            gc->Execute(world, 1);

        endGF = gf;
        if(world.GetPlayer(0).IsDefeated() || world.GetPlayer(1).IsDefeated())
            break;
    }

    const unsigned advP = side;
    const unsigned oppP = side == 0 ? 1u : 0u;
    const Stats adv = gather(world.GetPlayer(advP));
    const Stats opp = gather(world.GetPlayer(oppP));

    std::printf("{\"side\":%u,\"endgf\":%u,", side, endGF);
    printStats("adv", adv, true);
    printStats("opp", opp, false);
    std::printf("}\n");
    return 0;
}
