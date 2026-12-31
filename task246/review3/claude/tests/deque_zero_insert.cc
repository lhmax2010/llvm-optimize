// deque middle insertion of zero elements must leave a deque<vector<int>> unchanged
#include <deque>
#include <vector>
#include <cstdio>
#include <initializer_list>
#if __cplusplus > 202002L
#include <ranges>
#endif
typedef std::vector<int> V;
static int bad;
static void chk(const char* n, const std::deque<V>& d, const std::deque<V>& s) { bool ok = d == s; bad += !ok; std::printf("%-28s %s\n", n, ok ? "ok" : "CORRUPTED"); }
int main() {
  const std::deque<V> s{{1}, {2, 3}, {4}, {5, 6}, {7}}; const V e[1] = {}; const V x{9};
  for (int p = 0; p <= 5; ++p) {
    std::printf("pos %d\n", p);
    { auto d = s; d.insert(d.begin() + p, e, e); chk(" insert(first,last)", d, s); }
    { auto d = s; d.insert(d.begin() + p, std::initializer_list<V>()); chk(" insert(il)", d, s); }
    { auto d = s; d.insert(d.begin() + p, 0, x); chk(" insert(n=0,x)", d, s); }
    { auto d = s; d.erase(d.begin() + p, d.begin() + p); chk(" erase(empty)", d, s); }
#if __cplusplus > 202002L
    { auto d = s; d.insert_range(d.begin() + p, std::views::empty<V>); chk(" insert_range(empty)", d, s); }
#endif
  }
  return bad;
}
