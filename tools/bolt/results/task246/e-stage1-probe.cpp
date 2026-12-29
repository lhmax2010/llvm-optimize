#include <algorithm>
#include <array>
#include <cassert>
#include <flat_map>
#include <flat_set>
#include <mdspan>
#include <type_traits>
#include <utility>

int main()
{
  std::pair<int, int> pairs[] = {{3, 30}, {1, 10}, {2, 20}};
  std::flat_map<int, int> m(std::from_range, pairs);
  assert(m.size() == 3 && m.begin()->first == 1 && m.at(2) == 20);
  m.insert({4, 40});
  assert(m.erase(3) == 1 && m.find(3) == m.end());
  auto copy = m;
  assert(copy == m);
  std::flat_map<int, int> empty;
  m.swap(empty);
  assert(m.empty() && empty == copy);

  std::flat_multimap<int, int> mm(std::from_range, pairs);
  mm.insert({2, 21});
  auto mr = mm.equal_range(2);
  assert(mr.second - mr.first == 2 && mm.erase(2) == 2);
  auto mcopy = mm;
  std::flat_multimap<int, int> mempty;
  mempty.swap(mm);
  assert(mm.empty() && std::equal(mempty.begin(), mempty.end(), mcopy.begin(), mcopy.end()));

  int keys[] = {3, 1, 2};
  std::flat_set<int> s(std::from_range, keys);
  assert(*s.begin() == 1 && s.contains(2));
  s.insert(4);
  assert(s.erase(3) == 1 && !s.contains(3));
  auto scopy = s;
  std::flat_set<int> sempty;
  sempty.swap(s);
  assert(s.empty() && sempty == scopy);

  std::flat_multiset<int> ms(std::from_range, keys);
  ms.insert(2);
  auto sr = ms.equal_range(2);
  assert(sr.second - sr.first == 2 && ms.erase(2) == 2);
  auto mscopy = ms;
  std::flat_multiset<int> msempty;
  msempty.swap(ms);
  assert(ms.empty() && std::equal(msempty.begin(), msempty.end(), mscopy.begin(), mscopy.end()));

  using E = std::extents<unsigned, 2, std::dynamic_extent>;
  E ext(3);
  static_assert(E::rank() == 2 && E::rank_dynamic() == 1);
  assert(ext.extent(0) == 2 && ext.extent(1) == 3 && ext == E(3));
  int storage[] = {0, 1, 2, 3, 4, 5, 6, 7};
  std::mdspan<int, E> right(storage, ext);
  std::mdspan<int, E, std::layout_left> left(storage, ext);
  const std::layout_stride::mapping<E> mapping(ext, std::array<unsigned, 2>{4, 1});
  std::mdspan<int, E, std::layout_stride> stride(storage, mapping);
  assert((right[1, 2] == 5 && left[1, 2] == 5 && stride[1, 2] == 6));
  assert((right[1, 1] == 4 && left[1, 1] == 3 && stride[1, 1] == 5));
  assert(mapping.required_span_size() == 7 && mapping.is_unique() && !mapping.is_exhaustive());
  assert(stride.stride(0) == 4 && stride.stride(1) == 1);
  auto spare = right;
  spare[0, 1] = 10;
  swap(spare, right);
  assert((right[0, 1] == 10));
#if defined(__cpp_lib_submdspan)
  auto one_row = std::submdspan(right, 1, std::full_extent);
  assert(one_row.extent(0) == 3 && one_row[2] == 5);
#endif
}
