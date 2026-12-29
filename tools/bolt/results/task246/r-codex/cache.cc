#include <unordered_map>
#include <unordered_set>
#include <cassert>
#include <cstdio>
struct Hash {
 static int calls;
 std::size_t operator()(int i) const { ++calls;return 1+13*i; }
};
int Hash::calls;
int main(){
 std::unordered_multimap<int,int,Hash> t;
 t.rehash(13);
 for(int i=0;i<7;++i)t.emplace(100+i,i);
 Hash::calls=0;
 t={{1,10},{2,20},{1,11},{3,30},{1,12},{2,21}};
 assert(Hash::calls==6);t.rehash(97);assert(Hash::calls==6);
 for(auto x: {1,2,3}){
  auto g=t.equal_range(x);
  assert(t.bucket_size(t.bucket(x))==unsigned(4-x));
  int n=0,sum=0;for(;g.first!=g.second;++g.first){assert(g.first->first==x);++n;sum+=g.first->second;}
  assert(n==4-x && sum==(x==1?33:(x==2?41:30)));
 }
 std::unordered_multimap<int,int,Hash> q;
 q.insert(t.extract(1));q.merge(t);assert(q.count(1)==3&&t.empty());
 std::unordered_multiset<int,Hash> a,b;a={1,2,1,2,1};b.insert(a.extract(2));b.merge(a);
 assert(b.count(2)==2&&b.count(1)==3&&a.empty());
 puts("6 codes recomputed on reuse, no rehash calls to Hash, groups and node transfers OK");
}
