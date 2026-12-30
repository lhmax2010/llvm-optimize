// { dg-do run { target c++23 } }

#include <ranges>
#include <string>
#include <vector>
#include <testsuite_hooks.h>

int main()
{
  std::string s = std::vector<char>{'a', 'b'} | std::ranges::to<std::string>();
  VERIFY( s == "ab" );
  s.append_range(std::string("x"));
  VERIFY( s == "abx" );
  s.insert_range(s.begin() + 1, std::vector<char>{'y'});
  VERIFY( s == "aybx" );
  s.assign_range(std::string("abc"));
  VERIFY( s == "abc" );
  s.replace_with_range(s.begin() + 1, s.begin() + 2, std::string("zz"));
  VERIFY( s == "azzc" );
}
