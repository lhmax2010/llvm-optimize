#include <deque>
#include <ranges>
#include <sstream>

int main() {
  std::deque<int> a{1, 4};
  int v[] = {2, 3};
#ifdef INPUT_ONLY
  std::istringstream stream("2 3");
  auto input = std::views::istream<int>(stream);
  a.insert_range(a.begin()+1, input);
#else
  a.insert_range(a.begin()+1, v);
#endif
}
