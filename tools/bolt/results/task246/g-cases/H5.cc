#include <unordered_map>
int main() {
  using value = std::pair<const int, int>;
  value v[]{ {1,5} };
  std::allocator<value> a;
  std::unordered_map<int,int> u(v,v+1,a);
  std::unordered_multimap<int,int> m(v,v+1,a);
  return u.size()!=m.size();
}
