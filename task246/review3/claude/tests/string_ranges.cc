// 0024: value checks for range members with volatile, proxy, rvalue, input-only and self-overlapping sources
#include <string>
#include <ranges>
#include <span>
#include <vector>
#include <deque>
#include <testsuite_iterators.h>
#include <testsuite_hooks.h>
namespace rg = std::ranges; namespace vw = std::views;
struct Px { char c; operator char() const { return c; } };
template<class C> void t() {
  using S = std::basic_string<C>; const S abc{C('a'), C('b'), C('c')};
  volatile C v[3] = {C('a'), C('b'), C('c')};
  VERIFY( S(std::from_range, v) == abc ); VERIFY( S(std::from_range, std::span<volatile C>(v)) == abc );
  S s; s.assign_range(v); VERIFY( s == abc ); s.append_range(v); VERIFY( s == abc + abc );
  s.replace_with_range(s.begin(), s.begin() + 3, v); VERIFY( s == abc + abc );
  s.insert_range(s.begin() + 1, v); VERIFY( s.size() == 9 && s.substr(1, 3) == abc );
  C a[3] = {C('a'), C('b'), C('c')};
  __gnu_test::test_input_range<C> ir(a); VERIFY( S(std::from_range, ir) == abc );
  __gnu_test::test_forward_range<C> fr(a); VERIFY( S(std::from_range, fr) == abc );
  __gnu_test::test_forward_range<volatile C> vr(v); VERIFY( S(std::from_range, vr) == abc );
  VERIFY( S(std::from_range, std::deque<C>(a, a + 3)) == abc );
  auto pr = a | vw::transform([](C c) { return Px{char(c)}; }); VERIFY( S(std::from_range, pr) == abc );
  VERIFY( S(std::from_range, std::vector<Px>{{'a'}, {'b'}, {'c'}}) == abc );
  VERIFY( S(std::from_range, std::vector<int>{'a', 'b', 'c'}) == abc );
  // overlap (string members copy the range first)
  s = abc; s.append_range(s); VERIFY( s == abc + abc );
  s = abc; s.append_range(std::move(s)); VERIFY( s == abc + abc );
  s = abc; s.insert_range(s.begin() + 1, s | vw::reverse); VERIFY( s.size() == 6 && s[1] == C('c') && s[3] == C('a') );
  s = abc; s.assign_range(s | vw::reverse); VERIFY( s.size() == 3 && s[0] == C('c') && s[2] == C('a') );
  s = S(100, C('x')); s.append_range(S(200, C('y'))); VERIFY( s.size() == 300 && s[99] == C('x') && s[100] == C('y') );
  VERIFY( S(std::from_range, std::vector<C>{}).empty() );
}
#if _GLIBCXX_USE_CXX11_ABI
static_assert([] { std::string s = std::vector<char>{'a', 'b'} | rg::to<std::string>(); s.append_range(std::string("a long enough temporary string")); return s.size() == 32; }());
#endif
int main() { t<char>(); t<wchar_t>(); t<char8_t>(); }
