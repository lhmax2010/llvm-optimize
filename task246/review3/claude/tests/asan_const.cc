// append_range in constant evaluation, normal / reallocating / input-only, optionally with the ASan vector annotations
#include <vector>
#include <span>
constexpr bool f() {
  std::vector<int> v(3); int a[] = {1,2,3};
  v.append_range(std::span(a)); v.append_range(std::span(a)); v.push_back(1);
  return v.size() == 10 && v[3] == 1;
}
constexpr bool r() { std::vector<int> v(3); v.reserve(10); v.push_back(1); return v.size() == 4; }
#ifndef ONLY_RESERVE
static_assert(f());
#endif
static_assert(r());
int main() { return !f(); }
