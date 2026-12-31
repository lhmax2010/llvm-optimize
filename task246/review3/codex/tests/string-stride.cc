// PR119748 backport: a convertible pointer need not have the right stride.
#include <string>
#include <span>
#include <type_traits>
#include <cstdio>
struct unit { unsigned value; constexpr operator unsigned() const noexcept { return value; } };
struct wide : unit { unsigned extra; };
static_assert(std::is_trivial_v<unit> && std::is_standard_layout_v<unit>);
static_assert(std::is_convertible_v<wide*, const unit*>);
static_assert(sizeof(wide) > sizeof(unit));
int main() {
  wide a[] = {{{1}, 91}, {{2}, 92}, {{3}, 93}};
  std::basic_string<unit> s(std::from_range, std::span<wide>(a));
  std::printf("%zu %u %u %u\n",s.size(),s[0].value,s[1].value,s[2].value);
  return s.size()!=3 || s[0].value!=1 || s[1].value!=2 || s[2].value!=3;
}
