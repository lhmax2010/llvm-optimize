#include <compare>
#include <cstdio>
#include <flat_map>
#include <iterator>
#include <vector>
#include <ranges>
#include <utility>

static int moves;
struct value
{
  int n;
  value() = default;
  value(int i) : n(i) {}
  value(const value&) = default;
  value(value&& other) noexcept : n(other.n) { ++moves; }
  value& operator=(const value&) = default;
  value& operator=(value&& other) noexcept
  { n = other.n; ++moves; return *this; }
  auto operator<=>(const value&) const = default;
};

int main()
{
  std::pair<value,value> range[] = {{value(1),value(10)},
                                   {value(2),value(20)},
                                   {value(3),value(30)}};
  std::vector<value> keys, values;
  keys.reserve(3);
  values.reserve(3);
  std::flat_map<value,value> m(std::sorted_unique, std::move(keys), std::move(values));
  moves = 0;
  m.insert(std::sorted_unique, std::make_move_iterator(range),
           std::make_move_iterator(range + 3));
  std::printf("moves=%d size=%zu\n", moves, m.size());
  return moves != 6 || m.size() != 3;
}
