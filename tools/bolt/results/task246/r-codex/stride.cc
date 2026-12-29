#include <mdspan>
#include <array>
#ifndef INDEX
#define INDEX unsigned char
#endif
#ifndef STRIDE
#define STRIDE char16_t
#endif
using E=std::extents<INDEX,2,3>;
constexpr std::array<STRIDE,2> s={3,1};
constexpr std::layout_stride::mapping<E> m(E{},s);
static_assert(m(1,2)==5);
