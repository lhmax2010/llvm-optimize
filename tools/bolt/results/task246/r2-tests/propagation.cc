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
template<class T, bool propagate>
struct alloc {
  using value_type = T;
  using propagate_on_container_move_assignment = std::integral_constant<bool,propagate>;
  using propagate_on_container_copy_assignment = std::integral_constant<bool,propagate>;
  template<class U> struct rebind { using other = alloc<U,propagate>; };
  pool* p;
  explicit alloc(pool& v) noexcept : p(&v) {}
  template<class U> alloc(const alloc<U,propagate>& x) noexcept : p(x.p) {}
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
  template<class U> bool operator==(const alloc<U,propagate>& x) const { return p == x.p; }
  template<class U> bool operator!=(const alloc<U,propagate>& x) const { return p != x.p; }
};


template<bool propagate>
void check() {
  using A = alloc<int,propagate>;
  using U = std::unordered_set<int,std::hash<int>,std::equal_to<int>,A>;
  pool a,b;
  {
    U x{A(a)}, y{A(b)}, z{A(b)};
    x.insert({1,2,3,4});
    y.insert({5,6});
    z.insert(7);
    y = x;
    assert(y.size()==4 && y.count(1));
    assert(y.get_allocator().p==(propagate ? &a : &b));
    z = std::move(x);
    assert(z.size()==4 && z.count(2));
    assert(z.get_allocator().p==(propagate ? &a : &b));
    z = {11,12,13};
    assert(z.size()==3 && z.count(12));
    assert(z.get_allocator().p==(propagate ? &a : &b));
  }
  assert(a.live==0 && b.live==0);
}

int main() {
  check<false>();
  check<true>();
  std::puts("propagation ok");
}
