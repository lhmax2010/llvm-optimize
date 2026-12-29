#include <unordered_set>
struct hash { unsigned operator()(int) const {return 1;} };
int main() {
  std::unordered_multiset<int,hash> m;
  m = {7,1,7};
  return m.count(7)!=2;
}
