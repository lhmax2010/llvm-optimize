#include <algorithm>
#include <array>
#include <cassert>
#include <ranges>
#include <mdspan>
#include <flat_set>
#include <vector>
int main(){
 std::flat_set<int> f; f.emplace(); assert(f.size()==1&&*f.begin()==0);
 std::flat_multiset<int> g; g.emplace(); g.emplace(); assert(g.count(0)==2);
 using E=std::extents<int,2,3,4>;
 std::layout_stride::mapping<E> m(E{},std::array<short,3>{12,4,1});assert(m(1,2,3)==23);
 std::vector<int>v{3,2,1,6,4,5};
 auto even=[](int x){return x%2==0;};
 auto k=std::stable_partition(v.begin(),v.end(),even);
 assert(k-v.begin()==3&&(v==std::vector<int>{2,6,4,3,1,5}));
 std::reverse(v.begin(),v.end());
 auto end=std::ranges::stable_partition(v,even).begin();
 assert(end-v.begin()==3&&(v==std::vector<int>{4,6,2,5,1,3}));
 std::ranges::stable_sort(v);
 assert(std::ranges::is_sorted(v));
}
