#include <vector>
#include <cassert>
int alive;
struct item {
  item(int n) { if (!n) throw n; ++alive; }
  item(const item&) { ++alive; }
  ~item() { assert(alive > 0); --alive; }
};
int main() {
  int values[] = {7, 0};
  try { std::vector<item> v(std::from_range, values); return 1; }
  catch (int) { return alive; }
}
