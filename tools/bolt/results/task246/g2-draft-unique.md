# Draft for libstdc++ maintainers

## A failed rehash during unordered_set list assignment leaks a node

The allocator permits one node and rejects the larger bucket allocation. All live allocations should be released when the exception unwinds. Passing the raw node directly to insertion leaves it without an owner if rehash throws.

~~~cpp
#include <unordered_set>
#include <new>
int live;
template<class T> struct counted : std::allocator<T> {
  counted() = default;
  template<class U> counted(const counted<U>&) {}
  template<class U> struct rebind { using other = counted<U>; };
  T* allocate(std::size_t n) {
    if (n > 1) throw std::bad_alloc();
    auto p = std::allocator<T>::allocate(n);
    ++live;
    return p;
  }
  void deallocate(T* p, std::size_t n) {
    --live;
    std::allocator<T>::deallocate(p,n);
  }
};
int main() {
  try {
    std::unordered_set<int,std::hash<int>,std::equal_to<int>,counted<int>> s;
    s = {9};
  } catch (const std::bad_alloc&) { return live != 0; }
  return 2;
}
~~~

## Reproduction

Use g++ -std=gnu++17 -fsanitize=address,undefined -no-pie example.cc and run with leak detection enabled. A zero exit indicates success.

I used the GCC 14.2 compiler and runtime with upstream header overlays and definitions for unavailable configuration macros. Native builds of these upstream revisions remain unverified.

| Header revision | Mode | Execution |
|---|---|---|
| gcc15 ad160b7780162a0ccde449b40560e45e59c5243e | GNU++11 | FAIL (run 1) |
| gcc15 ad160b7780162a0ccde449b40560e45e59c5243e | GNU++17 | FAIL (run 1) |
| gcc16 582a0c2c1096a19f8ec44564e635e217e8043150 | GNU++11 | FAIL (run 1) |
| gcc16 582a0c2c1096a19f8ec44564e635e217e8043150 | GNU++17 | FAIL (run 1) |
| master b221fccdf3ea1b85b866fd657fa0a1f3a47a7bce | GNU++11 | FAIL (run 1) |
| master b221fccdf3ea1b85b866fd657fa0a1f3a47a7bce | GNU++17 | FAIL (run 1) |

## Suggested change

After duplicate detection, construct _Scoped_node from the reuse generator. Pass the owned pointer to _M_insert_unique_node and clear it only after insertion succeeds.
