#include <algorithm>
#include <new>
void* operator new(std::size_t, const std::nothrow_t&) noexcept { return nullptr; }
int main() {
  int a[80]{};
  a[0]=3;
  std::ranges::stable_sort(a);
  return a[79]!=3;
}
