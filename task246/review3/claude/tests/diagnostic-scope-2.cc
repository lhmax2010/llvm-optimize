// { dg-do compile }
// { dg-options "-std=gnu++11 -Wsystem-headers -Werror=c++17-extensions" }
// 0008: every if constexpr in hashtable.h must be inside a diagnostic push/pop region.
#include <unordered_map>
#include <unordered_set>
