#include <map>
#include <tuple>
#include <type_traits>
#include <cstdio>
template<class T> const char*name(){return __PRETTY_FUNCTION__;}
template<class P>auto test(P*p,int)->std::void_t<std::__iter_key_t<P*>,std::__iter_val_t<P*>>{
 using M=std::pair<std::__iter_key_t<P*>,std::__iter_val_t<P*>>;std::puts(name<M>());
}
template<class P>void test(P*,long){puts("no deduction");}
int main(){
 test((std::pair<const int,long>*)0,0);
 test((std::pair<const int,const long>*)0,0);
 test((std::pair<int,long&>*)0,0);
 test((std::pair<int&,long&>*)0,0);
 test((std::pair<const int&,const long&>*)0,0);
 test((std::pair<int&&,long&&>*)0,0);
 test((std::pair<volatile int,volatile long>*)0,0);
 test((std::tuple<int,long>*)0,0);
#ifdef OLDALLOC
 std::pair<const int,const long>a[]={{1,2}};
 std::map m(a,a+1,std::allocator<std::pair<const int,const long>>{});
 return m.begin()->second!=2;
#elif defined(REAL)
 int x=1;long y=5;std::pair<int&,long&> a[]={{x,y}};
 std::map m(a,a+1);y=6;return m.at(1)!=5;
#endif
}
