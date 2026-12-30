// { dg-do run { target c++23 } }

#include <debug/vector>
#include <ranges>
#include <span>
#include <testsuite_hooks.h>

struct item
{
  int value;
  bool relocated = false;
  item(int n) : value(n) { }
  item(const item&) = default;
  item(item&& x) noexcept : value(x.value), relocated(true) { }
};

int main()
{
  __gnu_debug::vector<item> v;
  v.reserve(4);
  v.emplace_back(1);
  v.emplace_back(2);
  auto first = v.begin();
  v.append_range(std::span(v.data(), 2));
  VERIFY( first->value == 1 && v.size() == 4 && v.back().value == 2 );

  // Look up each element by index so even a premature reallocation
  // produces an observable result without reading a dangling pointer.
  while (v.size() < v.capacity())
    v.emplace_back(3);
  const auto n = v.size();
  auto src = std::views::iota(0, 2)
    | std::views::transform([&](int i) -> const item& { return v[i]; });
  v.append_range(src);
  VERIFY( v.size() == n + 2 );
  VERIFY( v[n].value == 1 && v[n+1].value == 2 );
  VERIFY( !v[n].relocated && !v[n+1].relocated );
}
