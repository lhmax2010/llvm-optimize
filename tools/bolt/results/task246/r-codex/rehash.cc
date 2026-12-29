#include <unordered_set>
#include <cstdio>
#include <cassert>
static int live=0;
template<class T> struct A {
 using value_type=T;
 A()=default;template<class U>A(const A<U>&){}
 T* allocate(std::size_t n){
  std::printf("allocate n=%zu\n",n);
  if(n>1)throw std::bad_alloc();
  auto p=std::allocator<T>().allocate(n);++live;return p;
 }
 void deallocate(T*p,std::size_t n){--live;std::allocator<T>().deallocate(p,n);}
 bool operator==(const A&)const{return true;}
 bool operator!=(const A&)const{return false;}
};
int main(){
 setbuf(stdout,nullptr);
 try{
#ifdef UNIQUE
 std::unordered_set<int,std::hash<int>,std::equal_to<int>,A<int>> t;
#else
 std::unordered_multiset<int,std::hash<int>,std::equal_to<int>,A<int>> t;
#endif
 t={42};return 3;
 }catch(const std::bad_alloc&){std::printf("outstanding=%d\n",live);}
 return live?2:0;
}
