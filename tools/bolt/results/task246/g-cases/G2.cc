#include <vector>
#include <ranges>
#include <stdexcept>
int main() {
  auto seq = std::views::iota(0ul, -4ul);
  try { std::vector<bool> v(std::from_range, seq); }
  catch (const std::length_error&) { return 0; }
  return 1;
}
