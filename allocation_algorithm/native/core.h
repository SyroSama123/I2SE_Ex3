#pragma once
#include <algorithm>
#include <cmath>
#include <string>
#include <vector>
#include <stdexcept>
struct Job { std::string id; double time; int src,dst; };
struct Stop { int floor; std::vector<Job> drop,pick; };
struct Elevator {
 std::string id; int floor=0,cap=0; double speed=0; std::vector<int> served; std::vector<Job> jobs,on; int index=0,dir=1; bool first=true;
 bool serves(int f) const {return std::binary_search(served.begin(),served.end(),f);}
};
class Core {
 std::vector<Elevator> cars; size_t next=0; std::string mode="alg_1";
 public:
 bool select(const std::string& s){if(s!="alg_1"&&s!="alg_linear"&&s!="alg_nearest"&&s!="alg_scan"&&s!="alg_look")return false; mode=s;return true;}
 std::string name() const{return mode;}
 bool dynamic() const{return mode=="alg_linear"||mode=="alg_scan"||mode=="alg_look";}
 void reset(){cars.clear();next=0;}
 bool add(Elevator e){std::sort(e.served.begin(),e.served.end());if(e.cap<=0||e.speed<=0||!e.serves(e.floor))return false;e.index=int(std::lower_bound(e.served.begin(),e.served.end(),e.floor)-e.served.begin());e.dir=mode=="alg_linear"&&e.index==int(e.served.size())-1?-1:1;cars.push_back(e);return true;}
 Elevator* find(const std::string& id){for(auto& e:cars)if(e.id==id)return &e;return nullptr;}
 Elevator* assign(Job j){Elevator* best=nullptr;double bc=0;for(size_t k=0;k<cars.size();++k){auto& e=cars[mode=="alg_linear"?next:k];if(mode=="alg_linear")next=(next+1)%cars.size();if(!e.serves(j.src)||!e.serves(j.dst))continue;double cost=std::abs(double(e.floor)-j.src);if(mode=="alg_1"){double p=e.floor;cost=0;for(auto& q:e.jobs){cost+=std::abs(p-q.src)+std::abs(double(q.src)-q.dst)+2;p=q.dst;}cost=(cost+std::abs(p-j.src))/e.speed;}if(!best||cost<bc||(cost==bc&&e.id<best->id)){best=&e;bc=cost;}if(mode=="alg_linear")break;}if(best)best->jobs.push_back(j);return best;}
 std::vector<Stop> plan(Elevator& e){
 if(mode=="alg_linear"){if(e.first)e.first=false;else if(e.served.size()>1)e.index+=e.dir;if(e.index==int(e.served.size())-1)e.dir=-1;else if(e.index==0)e.dir=1;return {{e.served[e.index],{},{}}};}
 if(dynamic()){
 if(e.jobs.empty()&&e.on.empty())return {};int p=e.floor,d=e.dir;auto candidates=[&](int dir){std::vector<int> a;for(auto& j:e.on)if((j.dst-p)*dir>=0)a.push_back(j.dst);if(e.on.size()<size_t(e.cap))for(auto& j:e.jobs)if((j.src-p)*dir>=0&&(j.dst-j.src)*dir>0)a.push_back(j.src);return a;};auto a=candidates(d);if(a.empty()){int end=d>0?e.served.back():e.served.front();if(mode=="alg_scan"&&p!=end)return {{end,{},{}}};int target=p;for(auto& j:e.jobs)if((j.src-p)*d>(target-p)*d)target=j.src;if(target!=p&&e.on.size()<size_t(e.cap)){e.dir=-d;return {{target,{},{}}};}d=-d;e.dir=d;a=candidates(d);}if(a.empty()){for(auto& j:e.on)a.push_back(j.dst);if(a.empty())for(auto& j:e.jobs)a.push_back(j.src);int target=*std::min_element(a.begin(),a.end(),[&](int x,int y){return std::make_pair(std::abs(double(x)-p),x)<std::make_pair(std::abs(double(y)-p),y);});if(e.on.empty())for(auto& j:e.jobs)if(j.src==target){e.dir=j.dst>target?1:-1;break;}return {{target,{},{}}};}return {{*std::min_element(a.begin(),a.end(),[&](int x,int y){return (x-p)*d<(y-p)*d;}),{},{}}};}
 if(e.jobs.empty())return {};int src=e.jobs.front().src;std::vector<Job> batch;std::vector<int> dest;for(auto& j:e.jobs){if(j.src!=src||batch.size()>=size_t(e.cap))break;batch.push_back(j);if(std::find(dest.begin(),dest.end(),j.dst)==dest.end())dest.push_back(j.dst);}std::sort(dest.begin(),dest.end(),[&](int a,int b){return std::make_pair(std::abs(double(a)-src),a)<std::make_pair(std::abs(double(b)-src),b);});std::vector<Stop> out={{src,{},batch}};for(int f:dest){Stop s{f,{},{}};for(auto& j:batch)if(j.dst==f)s.drop.push_back(j);out.push_back(s);}return out;}
 Stop boarding(Elevator& e,int f,double t){Stop s{f,{},{}};for(auto& j:e.on)if(j.dst==f)s.drop.push_back(j);e.on.erase(std::remove_if(e.on.begin(),e.on.end(),[&](const Job& j){return j.dst==f;}),e.on.end());if(mode!="alg_linear"){if(f==e.served.back())e.dir=-1;else if(f==e.served.front())e.dir=1;}for(auto it=e.jobs.begin();it!=e.jobs.end();){if(e.on.size()<size_t(e.cap)&&it->src==f&&it->time<=t+1e-9&&(it->dst-f)*e.dir>0){s.pick.push_back(*it);e.on.push_back(*it);it=e.jobs.erase(it);}else ++it;}return s;}
 void complete(Elevator& e,const std::string& id){if(!dynamic())e.jobs.erase(std::remove_if(e.jobs.begin(),e.jobs.end(),[&](const Job& j){return j.id==id;}),e.jobs.end());}
};
