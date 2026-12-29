#include <vector>
int main() {
  std::vector<bool> v{false};
  bool b[]{true,true};
  auto pos = v.insert_range(v.begin(),b);
  return pos != v.begin();
}
