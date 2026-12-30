# Draft for libstdc++ maintainers

## Initializer-list assignment can separate equivalent unordered keys

The two equivalent elements must remain adjacent and count(7) must return two. With a constant hash, the unique insertion primitive places the intervening key inside that group.

~~~cpp
#include <unordered_set>
struct hash { unsigned operator()(int) const {return 1;} };
int main() {
  std::unordered_multiset<int,hash> m;
  m = {7,1,7};
  return m.count(7)!=2;
}
~~~

## Reproduction

Use g++ -std=gnu++17 -fsanitize=address,undefined -no-pie example.cc and run with leak detection enabled. A zero exit indicates success.

I used the GCC 14.2 compiler and runtime with upstream header overlays and definitions for unavailable configuration macros. Native builds of these upstream revisions remain unverified.

| Header revision | Mode | Execution |
|---|---|---|
| gcc15 ad160b7780162a0ccde449b40560e45e59c5243e | GNU++17 | FAIL (run 1) |
| gcc16 582a0c2c1096a19f8ec44564e635e217e8043150 | GNU++17 | FAIL (run 1) |
| master b221fccdf3ea1b85b866fd657fa0a1f3a47a7bce | GNU++17 | FAIL (run 1) |

## Suggested change

Use _M_insert_multi_node for non-unique containers, with a scoped node guarding the allocation. Retain the duplicate check and unique insertion for unique containers.
