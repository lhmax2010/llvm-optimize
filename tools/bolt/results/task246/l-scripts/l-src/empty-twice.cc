// { dg-do run { target c++11 } }

#include <deque>
#include <vector>
#include <testsuite_hooks.h>

int main()
{
  using V = std::vector<int>;
  std::deque<V> d{{1}, {2, 3}, {4}, {5, 6}, {7}};
  const auto saved = d;
  const V empty[1] = {};
  d.insert(d.begin() + 1, empty, empty);
  VERIFY( d == saved );
  d.insert(d.end() - 1, empty, empty);
  VERIFY( d == saved );
}
