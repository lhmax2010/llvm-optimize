// Exercise boundary sizes, insertion aliases and stateful allocator ownership.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdio>
#include <deque>
#include <memory>
#include <queue>
#include <unordered_map>
#include <unordered_set>
#include <vector>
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

static void allocators() {
  for (int n : {0,1,63,64,65,129}) {
    pool a,b;
    {
      using V = std::vector<bool,alloc<bool>>;
      V x(n,true,alloc<bool>(a));
      V y(std::move(x),alloc<bool>(b));
      assert(y.size() == unsigned(n) && std::count(y.begin(),y.end(),true)==n);
      y.push_back(false);
      assert(!y.back());
      x.clear();
      x.push_back(true);
      assert(x.front());
    }
    assert(a.live==0 && b.live==0);
  }
}

int main() {
  static_assert(std::is_aggregate<std::array<int,0>>::value);
  static_assert(std::is_nothrow_move_constructible<std::vector<int>>::value);
  allocators();
  std::deque<int> d{1,2,3,4,5};
  auto it=d.emplace(d.begin()+2,d.back());
  assert(it==d.begin()+2 && *it==5 && d.back()==5);
  std::unordered_map<int,int> m;
  m.max_load_factor(0.25f);
  m={{1,2},{2,3},{1,2}};
  assert(m.size()==2 && m.at(2)==3);
  m={};
  assert(m.empty());
  m.emplace(9,1);
  assert(m.at(9)==1);
  std::unordered_set<int> s{0,1,2,3};
  s.reserve(100);
  s={5,6,6,7};
  assert(s.size()==3 && s.count(5) && !s.count(1));
  std::priority_queue<int> q;
  q.push(1); q.push(9); q.push(4);
  assert(q.top()==9);
  std::puts("containers ok");
}
