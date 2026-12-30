// Exercise boundary sizes, insertion aliases and stateful allocator ownership.
#include <cassert>
#include <cstdio>
#include <memory>
#include <unordered_set>
#include <type_traits>

struct pool {
  int live = 0;
  int calls = 0;
  int fail = -1;
};
template<class T>
struct alloc {
  using value_type = T;
  pool* p;
  explicit alloc(pool& v) noexcept : p(&v) {}
  template<class U> alloc(const alloc<U>& x) noexcept : p(x.p) {}
  T* allocate(std::size_t n) {
    if (p->calls++ == p->fail) throw std::bad_alloc();
    T* q = std::allocator<T>{}.allocate(n);
    ++p->live;
    return q;
  }
  void deallocate(T* q, std::size_t n) {
    --p->live;
    std::allocator<T>{}.deallocate(q,n);
  }
  template<class U> bool operator==(const alloc<U>& x) const { return p == x.p; }
  template<class U> bool operator!=(const alloc<U>& x) const { return p != x.p; }
};

int main() {
  for (int failure : {-1,0,1,2,3,4,5,6,7}) {
    pool a,b;
    {
      using U = std::unordered_set<int,std::hash<int>,std::equal_to<int>,alloc<int>>;
      U src({1,2,3,4,5,6},alloc<int>(a));
      b.fail=failure;
      try {
        U dst(std::move(src),alloc<int>(b));
        assert(dst.get_allocator().p==&b && dst.size()==6 && dst.count(4));
      } catch (const std::bad_alloc&) {}
    }
    assert(a.live==0 && b.live==0);
  }
  std::puts("allocator ok");
}
