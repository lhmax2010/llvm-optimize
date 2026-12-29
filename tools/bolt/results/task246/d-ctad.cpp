#include <map>
#include <type_traits>
#include <unordered_map>
#include <utility>

int main() {
  std::pair<const long, const float> values[] = {{1, 2.0}};
  std::map m(std::from_range, values);
  std::multimap mm(std::from_range, values);
  std::unordered_map um(std::from_range, values);
  std::unordered_multimap umm(std::from_range, values);
  static_assert(std::is_same_v<decltype(m), std::map<long, float>>);
  static_assert(std::is_same_v<decltype(mm), std::multimap<long, float>>);
  static_assert(std::is_same_v<decltype(um), std::unordered_map<long, float>>);
  static_assert(std::is_same_v<decltype(umm), std::unordered_multimap<long, float>>);
}
