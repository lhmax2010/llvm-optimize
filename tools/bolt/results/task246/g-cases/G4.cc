#include <vector>
#include <span>
int main() {
  std::vector<int> v{7, 8, 9};
  v.append_range(std::span(v).last(2));
  return v != std::vector<int>{7,8,9,8,9};
}
