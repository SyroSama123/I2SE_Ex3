#pragma once
#include <algorithm>
#include <cmath>
#include <string>
#include <vector>
#include <stdexcept>
#include <utility>
struct Job { std::string id; double time; int src,dst; };
struct Stop { int floor; std::vector<Job> drop,pick; };
struct Elevator {
 std::string id; int floor=0,cap=0; double speed=0, accel=1, doors=0, handling=0; std::vector<Stop> committed, pending; std::vector<int> served; std::vector<Job> jobs,on; int index=0,dir=1; bool first=true;
 bool serves(int f) const {return std::binary_search(served.begin(),served.end(),f);}
};
class Core {
 std::vector<Elevator> cars; size_t next=0; std::vector<Job> history; double now=0; std::string mode="alg_1";
 bool standby() const {return mode.find("alg_standby_")==0;}
 bool look_standby() const {return mode=="alg_standby_look";}
 bool advanced() const {return mode=="alg_eta"||mode=="alg_insertion"||(standby()&&!look_standby());}
 double travel(const Elevator& e,int a,int b) const {double d=std::abs(double(a)-b), r=e.speed/e.accel;return d<=e.speed*r?2*std::sqrt(d/e.accel):d/e.speed+r;}
 double duration(const Elevator& e,const std::vector<Stop>& route,int p) const {double t=0;for(auto& s:route){t+=travel(e,p,s.floor)+e.doors+e.handling*(s.pick.size()+s.drop.size());p=s.floor;}return t;}
 int endpoint(const Elevator& e) const {return e.committed.empty()?e.floor:e.committed.back().floor;}
 std::vector<Stop> insert(const std::vector<Stop>& route,const Job& j,size_t a,size_t b) const {auto r=route;r.insert(r.begin()+a,Stop{j.src,{}, {j}});r.insert(r.begin()+b,Stop{j.dst,{j},{}});return r;}
 bool feasible(const Elevator& e,const std::vector<Stop>& r) const {int n=0;for(auto& s:r){n-=int(s.drop.size());if(n<0)return false;n+=int(s.pick.size());if(n>e.cap)return false;}return n==0;}
 double journey(const Elevator& e,const std::vector<Stop>& r,int p) const {double t=0,c=0;for(auto& s:r){t+=travel(e,p,s.floor)+e.doors/2;c+=t*s.drop.size();t+=e.doors/2+e.handling*(s.pick.size()+s.drop.size());p=s.floor;}return c;}
 int standby_floor(const Elevator& e) const {
  double window=std::max(60.0,14400.0/(1+history.size()));
  std::vector<double> weights(e.served.size(),0);
  for(auto& j:history){auto it=std::lower_bound(e.served.begin(),e.served.end(),j.src);if(it==e.served.end()||*it!=j.src)continue;double z=std::max(0.0,now-j.time)/window;weights[it-e.served.begin()]+=mode=="alg_standby_exp"?std::exp(-z):mode=="alg_standby_linear"?std::max(0.0,1-z):std::max(0.0,1-z*z);}
  for(size_t i=0;i<weights.size();++i)weights[i]=.7*weights[i]+.3*std::exp(-std::pow(double(e.served[i])-e.floor,2)/2);
  double best=0;int target=e.floor;bool first=true;
  for(size_t i=0;i<weights.size();++i){int f=e.served[i];double score=0;if(mode=="alg_standby_greedy")score=-weights[i];else for(size_t k=0;k<weights.size();++k)score+=weights[k]*std::abs(double(e.served[k])-f);if(first||score<best||(score==best&&std::abs(double(f)-e.floor)<std::abs(double(target)-e.floor))){first=false;best=score;target=f;}}
  return target;
 }

 public:
 bool select(const std::string& s){if(s!="alg_1"&&s!="alg_linear"&&s!="alg_nearest"&&s!="alg_scan"&&s!="alg_look"&&s!="alg_eta"&&s!="alg_insertion"&&s!="alg_standby_greedy"&&s!="alg_standby_linear"&&s!="alg_standby_exp"&&s!="alg_standby_quadratic"&&s!="alg_standby_clean"&&s!="alg_standby_look")return false; mode=s;return true;}
 std::string name() const{return mode;}
 bool dynamic() const{return mode=="alg_linear"||mode=="alg_scan"||mode=="alg_look"||look_standby();}
 void reset(){cars.clear();history.clear();now=0;next=0;}
 bool add(Elevator e){std::sort(e.served.begin(),e.served.end());if(e.cap<=0||e.speed<=0||!e.serves(e.floor))return false;e.index=int(std::lower_bound(e.served.begin(),e.served.end(),e.floor)-e.served.begin());e.dir=mode=="alg_linear"&&e.index==int(e.served.size())-1?-1:1;cars.push_back(e);return true;}
 void state(Elevator& e,int floor,size_t remaining){e.floor=floor;if(advanced()&&remaining<e.committed.size())e.committed.erase(e.committed.begin(),e.committed.end()-remaining);}
 Elevator* find(const std::string& id){for(auto& e:cars)if(e.id==id)return &e;return nullptr;}
 Elevator* assign(Job j){Elevator* best=nullptr;double bc=0;now=j.time;if(standby()){history.push_back(j);while(history.size()>256)history.erase(history.begin());}if(advanced()){std::vector<Stop> chosen;for(auto& e:cars){if(!e.serves(j.src)||!e.serves(j.dst))continue;int p=endpoint(e);double cost=0;std::vector<Stop> candidate;if(mode=="alg_insertion"){bool found=false;double base=journey(e,e.pending,p);for(size_t a=0;a<=e.pending.size();++a)for(size_t b=a+1;b<=e.pending.size()+1;++b){auto r=insert(e.pending,j,a,b);if(!feasible(e,r))continue;double v=journey(e,r,p)-base;if(!found||v<cost){found=true;cost=v;candidate=std::move(r);}}cost+=duration(e,e.committed,e.floor);}else{candidate=insert(e.pending,j,e.pending.size(),e.pending.size()+1);int end=e.pending.empty()?p:e.pending.back().floor;cost=duration(e,e.committed,e.floor)+duration(e,e.pending,p)+travel(e,end,j.src);}if(!best||cost<bc||(cost==bc&&e.id<best->id)){best=&e;bc=cost;chosen=std::move(candidate);}}if(best)best->pending=std::move(chosen);return best;}for(size_t k=0;k<cars.size();++k){auto& e=cars[mode=="alg_linear"?next:k];if(mode=="alg_linear")next=(next+1)%cars.size();if(!e.serves(j.src)||!e.serves(j.dst))continue;double cost=std::abs(double(e.floor)-j.src);if(mode=="alg_1"){double p=e.floor;cost=0;for(auto& q:e.jobs){cost+=std::abs(p-q.src)+std::abs(double(q.src)-q.dst)+2;p=q.dst;}cost=(cost+std::abs(p-j.src))/e.speed;}if(!best||cost<bc||(cost==bc&&e.id<best->id)){best=&e;bc=cost;}if(mode=="alg_linear")break;}if(best)best->jobs.push_back(j);return best;}
 std::vector<Stop> plan(Elevator& e){
 if(advanced()){e.committed.clear();if(!e.pending.empty()){e.committed.swap(e.pending);return e.committed;}if(standby()&&!history.empty()){int f=standby_floor(e);if(f!=e.floor){e.committed={{f,{},{}}};return e.committed;}}return {};}
 if(mode=="alg_linear"){if(e.first)e.first=false;else if(e.served.size()>1)e.index+=e.dir;if(e.index==int(e.served.size())-1)e.dir=-1;else if(e.index==0)e.dir=1;return {{e.served[e.index],{},{}}};}
 if(dynamic()){
 if(e.jobs.empty()&&e.on.empty()){if(look_standby()&&!history.empty()){int f=standby_floor(e);if(f!=e.floor)return {{f,{},{}}};}return {};}int p=e.floor,d=e.dir;auto candidates=[&](int dir){std::vector<int> a;for(auto& j:e.on)if((j.dst-p)*dir>=0)a.push_back(j.dst);if(e.on.size()<size_t(e.cap))for(auto& j:e.jobs)if((j.src-p)*dir>=0&&(j.dst-j.src)*dir>0)a.push_back(j.src);return a;};auto a=candidates(d);if(a.empty()){int end=d>0?e.served.back():e.served.front();if(mode=="alg_scan"&&p!=end)return {{end,{},{}}};int target=p;for(auto& j:e.jobs)if((j.src-p)*d>(target-p)*d)target=j.src;if(target!=p&&e.on.size()<size_t(e.cap)){e.dir=-d;return {{target,{},{}}};}d=-d;e.dir=d;a=candidates(d);}if(a.empty()){for(auto& j:e.on)a.push_back(j.dst);if(a.empty())for(auto& j:e.jobs)a.push_back(j.src);int target=*std::min_element(a.begin(),a.end(),[&](int x,int y){return std::make_pair(std::abs(double(x)-p),x)<std::make_pair(std::abs(double(y)-p),y);});if(e.on.empty())for(auto& j:e.jobs)if(j.src==target){e.dir=j.dst>target?1:-1;break;}return {{target,{},{}}};}return {{*std::min_element(a.begin(),a.end(),[&](int x,int y){return (x-p)*d<(y-p)*d;}),{},{}}};}
 if(e.jobs.empty())return {};int src=e.jobs.front().src;std::vector<Job> batch;std::vector<int> dest;for(auto& j:e.jobs){if(j.src!=src||batch.size()>=size_t(e.cap))break;batch.push_back(j);if(std::find(dest.begin(),dest.end(),j.dst)==dest.end())dest.push_back(j.dst);}std::sort(dest.begin(),dest.end(),[&](int a,int b){return std::make_pair(std::abs(double(a)-src),a)<std::make_pair(std::abs(double(b)-src),b);});std::vector<Stop> out={{src,{},batch}};for(int f:dest){Stop s{f,{},{}};for(auto& j:batch)if(j.dst==f)s.drop.push_back(j);out.push_back(s);}return out;}
 Stop boarding(Elevator& e,int f,double t){Stop s{f,{},{}};for(auto& j:e.on)if(j.dst==f)s.drop.push_back(j);e.on.erase(std::remove_if(e.on.begin(),e.on.end(),[&](const Job& j){return j.dst==f;}),e.on.end());if(mode!="alg_linear"){if(f==e.served.back())e.dir=-1;else if(f==e.served.front())e.dir=1;}for(auto it=e.jobs.begin();it!=e.jobs.end();){if(e.on.size()<size_t(e.cap)&&it->src==f&&it->time<=t+1e-9&&(it->dst-f)*e.dir>0){s.pick.push_back(*it);e.on.push_back(*it);it=e.jobs.erase(it);}else ++it;}return s;}
 void complete(Elevator& e,const std::string& id){if(!dynamic())e.jobs.erase(std::remove_if(e.jobs.begin(),e.jobs.end(),[&](const Job& j){return j.id==id;}),e.jobs.end());}
};
