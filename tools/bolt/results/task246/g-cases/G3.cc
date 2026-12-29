#include <vector>
#include <array>
int main() {
  std::vector<std::vector<int>> v{{42},{7}};
  v.insert_range(v.begin(), std::array<std::vector<int>,0>{});
  return v[0].empty() || v[1].empty();
}
