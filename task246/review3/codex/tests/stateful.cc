// The allocator actually used by the table must be the one passed by the caller.
#include <unordered_map>
#include <unordered_set>
#include <cassert>
template<class T> struct alloc {
  using value_type=T;
  int id;
  alloc()=delete;
  explicit alloc(int n):id(n){}
  template<class U> alloc(const alloc<U>& a):id(a.id){}
  T* allocate(std::size_t n){ return std::allocator<T>().allocate(n); }
  void deallocate(T* p,std::size_t n){ std::allocator<T>().deallocate(p,n); }
  template<class U> bool operator==(const alloc<U>& a) const { return id==a.id; }
  template<class U> bool operator!=(const alloc<U>& a) const { return id!=a.id; }
};
template<class C> void check(typename C::value_type v) {
  typename C::allocator_type a(123);
  C x(&v,&v+1,a);
  C y({v},a);
  assert(x.size()==1 && y.size()==1);
  assert(x.get_allocator().id==123 && y.get_allocator().id==123);
}
int main() {
  using H=std::hash<int>;
  using E=std::equal_to<int>;
  using A=alloc<std::pair<const int,int>>;
  check<std::unordered_map<int,int,H,E,A>>({1,2});
  check<std::unordered_multimap<int,int,H,E,A>>({1,2});
  check<std::unordered_set<int,H,E,alloc<int>>>(1);
  check<std::unordered_multiset<int,H,E,alloc<int>>>(1);
}
