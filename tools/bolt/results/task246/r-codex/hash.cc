#include <unordered_map>
#include <unordered_set>
#include <cassert>
#include <cstdio>
#include <utility>
#include <type_traits>
#include <algorithm>
struct State {long blocks=0; int id;};
static int h=-1,e=-1,throws=0,runs=0;
static void tick(int& n){ if(n==0)throw 777; if(n>0)--n; }
struct Hash {size_t operator()(int)const{tick(h);return 4;}};
struct Fast {size_t operator()(int)const noexcept{return 4;}};
struct Eq {bool operator()(int a,int b)const{tick(e);return a==b;}};
template<class V,bool C,bool M> struct Alloc {
 using value_type=V;
 using propagate_on_container_copy_assignment=std::integral_constant<bool,C>;
 using propagate_on_container_move_assignment=std::integral_constant<bool,M>;
 template<class U>struct rebind{using other=Alloc<U,C,M>;};
 State *s;
 Alloc(State *t=nullptr):s(t){}
 template<class U>Alloc(const Alloc<U,C,M>&t):s(t.s){}
 V* allocate(size_t n){V*p=std::allocator<V>().allocate(n);++s->blocks;return p;}
 void deallocate(V*p,size_t n){assert(s->blocks>0);--s->blocks;std::allocator<V>().deallocate(p,n);}
 bool operator==(const Alloc&x)const{return s==x.s;}
 bool operator!=(const Alloc&x)const{return s!=x.s;}
};
template<class T>void check(T& t,bool all){
 const int key[]={1,2,1,3,1,2}; int seen[6]={};
 for(auto& x:t){int j=x.second-10;assert(j>=0&&j<6&&key[j]==x.first);assert(!seen[j]++);}
 for(int i=0;i<6;i++)assert(seen[i]==(i<int(t.size())));
 if(all)assert(t.size()==6);
 for(int k=1;k<=3;k++){
  int count=std::count(key,key+t.size(),k);
  auto z=t.equal_range(k);assert(std::distance(z.first,z.second)==count&&t.count(k)==size_t(count));
  for(;z.first!=z.second;++z.first)assert(z.first->first==k);
 }
}
template<bool C,bool M,class H>void matrix(){
 using A=Alloc<std::pair<const int,int>,C,M>;
 using T=std::unordered_multimap<int,int,H,Eq,A>;
 State a,b;
 for(int old:{0,2,12})for(int mode:{0,1,2})for(int n=0;n<(mode?16:1);n++){
  {
   T t(0,H{},Eq{},A(&a)); t.max_load_factor(.5f);
   for(int i=0;i<old;i++)t.emplace(4,i);
   h=mode==1?n:-1;e=mode==2?n:-1;
   bool ok=true;
   try{t={{1,10},{2,11},{1,12},{3,13},{1,14},{2,15}};}
   catch(int code){assert(code==777);ok=false;++throws;}
   ++runs;h=e=-1;
   check(t,ok);t.rehash(131);check(t,ok);
   assert(t.get_allocator().s==&a);
   t={{1,10},{2,11},{1,12},{3,13},{1,14},{2,15}};check(t,true);
   T dst(0,H{},Eq{},A(&b));dst=t;check(dst,true);assert(dst.get_allocator().s==(C?&a:&b));
   T other(0,H{},Eq{},A(&b));other=std::move(t);check(other,true);assert(other.get_allocator().s==(M?&a:&b));
  }
  assert(!a.blocks&&!b.blocks);
 }
}
template<bool C,bool M>void go(){matrix<C,M,Hash>();matrix<C,M,Fast>();}
int main(){
 go<0,0>();go<1,0>();go<0,1>();go<1,1>();
 std::unordered_multiset<int,Hash,Eq> t={4,5};t={1,2,1,3,1,2};assert(t.count(1)==3&&t.erase(2)==2);
 std::unordered_map<int,int,Hash,Eq> m;m={{1,1},{1,2},{2,3}};assert(m.size()==2);
 printf("assignments=%d caught=%d live_allocations=0\n",runs,throws);
}
