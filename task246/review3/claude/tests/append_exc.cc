// 0018: append_range under throwing copies/moves/allocations: strong guarantee on reallocation, no leaks, ASan annotation intact
#include <vector>
#include <span>
#include <ranges>
#include <cstdio>
#include <testsuite_iterators.h>
static int live, countdown = -1; static long bytes;
static void tick() { if (countdown >= 0 && countdown-- == 0) throw 1; }
struct T { int* p; T(int i) : p(new int(i)) { ++live; } T(const T& o) : p(nullptr) { tick(); p = new int(*o.p); ++live; }
  T(T&& o) noexcept(false) : p(nullptr) { tick(); p = o.p; o.p = new int(-1); ++live; } T& operator=(const T& o) { tick(); *p = *o.p; return *this; } ~T() { delete p; --live; } };
template<class U> struct A { using value_type = U; A() = default; template<class V> A(const A<V>&) {} U* allocate(std::size_t n) { tick(); bytes += n; return std::allocator<U>().allocate(n); }
  void deallocate(U* p, std::size_t n) { bytes -= n; std::allocator<U>().deallocate(p, n); } bool operator==(const A&) const = default; };
template<class Vec, class Rg> int sweep(const char* name, int cap, bool strong) {
  int bad = 0;
  for (int k = 0; k < 40; ++k) {
    { T src[3] = {10, 11, 12}; Vec v; v.reserve(cap); for (int i = 0; i < 4; ++i) v.emplace_back(i);
      bool thrown = false; countdown = k; try { v.append_range(Rg(src, src + 3)); } catch (int) { thrown = true; } countdown = -1;
      bool pre = v.size() >= 4; for (int i = 0; pre && i < 4; ++i) pre = *v[i].p == i;
      if (!pre || (thrown && strong && v.size() != 4) || (!thrown && v.size() != 7)) { ++bad; std::printf("%s k=%d size=%zu prefix %s\n", name, k, v.size(), pre ? "ok" : "BAD"); }
      v.reserve(v.capacity()); if (!thrown) k = 1000; }
    if (live || bytes) { ++bad; std::printf("%s leak live=%d bytes=%ld\n", name, live, bytes); live = 0; bytes = 0; }
  }
  return bad;
}
int main() {
  using F = std::span<T>; using I = __gnu_test::test_input_range<T>; int bad = 0;
  bad += sweep<std::vector<T>, F>("fwd realloc", 4, true); bad += sweep<std::vector<T>, F>("fwd room", 9, false);
  bad += sweep<std::vector<T, A<T>>, F>("fwd realloc alloc", 4, true); bad += sweep<std::vector<T>, I>("input realloc", 4, false);
  bad += sweep<std::vector<T, A<T>>, I>("input some room", 5, false); std::printf("bad=%d\n", bad); return bad != 0;
}
