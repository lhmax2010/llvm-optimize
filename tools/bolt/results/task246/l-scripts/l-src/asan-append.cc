// { dg-do run { target c++23 } }
// { dg-options "-D_GLIBCXX_SANITIZE_VECTOR" }

#include <vector>
#include <span>
#include <testsuite_hooks.h>

// When running with -fsanitize=address, check both sides of the boundary.
#if defined __SANITIZE_ADDRESS__ && _GLIBCXX_SANITIZE_STD_ALLOCATOR
extern "C" int __asan_address_is_poisoned(const volatile void*);
#endif

int main()
{
  std::vector<int> v(8, 42);
  v.resize(v.capacity(), 42);
  const auto n = v.size();
  int a[] = { 7 };
  v.append_range(std::span(a));
  VERIFY( v.size() == n + 1 && v.capacity() > v.size() );
  VERIFY( v.back() == 7 );
#if defined __SANITIZE_ADDRESS__ && _GLIBCXX_SANITIZE_STD_ALLOCATOR
  VERIFY( !__asan_address_is_poisoned(&v.back()) );
  VERIFY( __asan_address_is_poisoned(v.data() + v.size()) );
#endif
  v.push_back(9);
  VERIFY( v.back() == 9 );
#if defined __SANITIZE_ADDRESS__ && _GLIBCXX_SANITIZE_STD_ALLOCATOR
  VERIFY( !__asan_address_is_poisoned(&v.back()) );
#endif
}
