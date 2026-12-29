#include <map>
#include <tuple>
#include <type_traits>
#include <cstdio>
template<class P,class=void>struct ctad:std::false_type{};
template<class P>struct ctad<P,std::void_t<decltype(std::map((P*)0,(P*)0))>>:std::true_type{};
int main(){
 static_assert(!ctad<std::tuple<int,long>>::value);
 int x=1;long y=2;
 std::pair<const int,long> a[]={{x,y}};
 std::pair<const int,const long> b[]={{x,y}};
 std::pair<int,long&> c[]={{x,y}};
 std::map ma(a,a+1);std::map mb(b,b+1);std::map mc(c,c+1);
 static_assert(std::is_same_v<decltype(ma),std::map<int,long>>);
 y=7;
 printf("const-key=%ld const-mapped=%d ref-mapped=%d after-source-write=%ld tuple=no\n",
 ma.at(1),int(std::is_const_v<typename decltype(mb)::mapped_type>),
 int(std::is_reference_v<typename decltype(mc)::mapped_type>),mc.at(1));
}
