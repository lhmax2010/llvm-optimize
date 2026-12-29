#include <mdspan>
#include <array>
template<class T> bool test() {
  using E = std::extents<unsigned char,3>;
  std::layout_stride::mapping<E> m(E{},std::array<T,1>{1});
  return m.stride(0)==1;
}
int main(){return !test<char16_t>() || !test<wchar_t>();}
