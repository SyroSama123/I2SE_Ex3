#include "allocator.h"
#include <cstring>
static void writeJob(JsonArray a,const Job& j) {
    auto o=a.add<JsonObject>();
    o["request_id"]=j.id;
    o["time_s"]=j.time;
    o["src"]=j.src;
    o["dst"]=j.dst;
}
Elevator* ElevatorAllocator::find(const char* id) {
    if(id) for(auto& e:cars) if(e.id==id)return &e;
    return nullptr;
}
bool ElevatorAllocator::handle(const char* op, JsonVariantConst d, JsonDocument& reply) {
    auto fail=[&](const char* s) {
        reply.clear();
        reply["error"]=s;
        return false;
    };
    if(!op)return fail("Missing operation");
    reply["result"]=nullptr;
    if(!strcmp(op,"config")) {
        cars.clear();
        for(auto v:d["building"]["elevators"].as<JsonArrayConst>()) {
            Elevator e {
            };
            const char* id=v["id"];
            if(!id)return fail("Missing elevator ID");
            e.id=id;
            e.floor=v["initial_floor"].as<int>();
            e.speed=v["max_speed_floors_per_s"].as<double>();
            e.cap=std::min(v["max_persons"].as<int>(),std::max(1,int(v["max_weight_kg"].as<double>()/75)));
            auto f=v["floors"];
            e.range=f.is<JsonObjectConst>();
            if(e.range) {
                e.low=f["min"];
                e.high=f["max"];
            }
            else for(auto x:f.as<JsonArrayConst>())e.served.push_back(x.as<int>());
            if(e.speed<=0||e.cap<=0||!e.serves(e.floor))return fail("Invalid elevator configuration");
            cars.push_back(std::move(e));
        } if(cars.empty())return fail("No elevators");
        return true;
    }
    if(!strcmp(op,"dynamic_boarding")) {
        reply["result"]=false;
        return true;
    }
    if(!strcmp(op,"request")) {
        const char* id=d["request_id"];
        if(!id)return fail("Missing request ID");
        Job j {
            id,d["time_s"].as<double>(),d["src"].as<int>(),d["dst"].as<int>()
        };
        Elevator* best=nullptr;
        double bestCost=0;
        for(auto& e:cars) {
            if(!e.serves(j.src)||!e.serves(j.dst))continue;
            double p=e.floor,cost=0;
            for(auto& q:e.jobs) {
                cost+=std::abs(p-q.src)+std::abs(double(q.src)-q.dst)+2;
                p=q.dst;
            }
            cost=(cost+std::abs(p-j.src))/e.speed;
            if(!best||cost<bestCost||(cost==bestCost&&e.id<best->id)) {
                best=&e;
                bestCost=cost;
            }
        }
        if (!best) {
            return fail("No compatible elevator");
        }
        best->jobs.push_back(j);
        reply["result"]["request_id"]=j.id;
        reply["result"]["elevator_id"]=best->id;
        return true;
    }
    auto e=find(!strcmp(op,"plan")?d.as<const char*>():d["elevator_id"].as<const char*>());
    if(!e)return fail("Unknown elevator");
    if(!strcmp(op,"state")) {
        e->floor=d["floor"].as<int>();
        return true;
    }
    if(!strcmp(op,"complete")) {
        for(auto r:d["requests"].as<JsonArrayConst>()) {
            const char* id=r["request_id"];
            if(id)e->jobs.erase(std::remove_if(e->jobs.begin(),e->jobs.end(),[&](const Job& j){return j.id==id;}),e->jobs.end());
        }
        return true;
    }
    if(!strcmp(op,"plan")) {
        auto plan=reply["result"].to<JsonArray>();
        if(e->jobs.empty())return true;
        int src=e->jobs.front().src;
        std::vector<Job> batch;
        std::vector<int> dest;
        for(auto& j:e->jobs) {
            if(j.src!=src||batch.size()>=size_t(e->cap))break;
            batch.push_back(j);
            if(std::find(dest.begin(),dest.end(),j.dst)==dest.end())dest.push_back(j.dst);
        }
        auto stop=plan.add<JsonArray>();
        stop.add(src);
        stop.add<JsonArray>();
        auto pick=stop.add<JsonArray>();
        for(auto& j:batch)writeJob(pick,j);
        std::sort(dest.begin(),dest.end(),[&](int a,int b){auto x=std::abs(double(a)-src),y=std::abs(double(b)-src);return x==y?a<b:x<y;});
        for(int f:dest) {
            auto s=plan.add<JsonArray>();
            s.add(f);
            auto drop=s.add<JsonArray>();
            for(auto& j:batch)if(j.dst==f)writeJob(drop,j);
            s.add<JsonArray>();
        }
        return true;
    }
    return fail("Unknown operation");
}
