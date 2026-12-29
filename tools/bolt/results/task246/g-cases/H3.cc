#include <mdspan>
struct index_arg { operator int() && noexcept {return 2;} };
int main() {
  std::dextents<int,1> e(index_arg{});
  std::layout_right::mapping m(e);
  int data[]{1,2,3};
  std::mdspan<int,std::extents<int,3>> s(data);
  return e.extent(0)!=2 || m(index_arg{})!=2 || s[index_arg{}]!=3;
}
