#include <cassert>
#include <deque>
#include <forward_list>
#include <list>
#include <map>
#include <queue>
#include <set>
#include <stack>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

#ifndef EXPECT_RANGE
# ifdef __cpp_lib_containers_ranges
#  error Unexpected containers_ranges feature mode
# endif
#endif

int main() {
#ifdef EXPECT_RANGE
  static_assert(__cpp_lib_containers_ranges == 202202L);
  int a[] = {1, 2};
  char c[] = {'a', 'b'};
  std::pair<int, int> kv[] = {{1, 2}, {3, 4}};

  std::vector<int> v(std::from_range, a);
  v.assign_range(a);
  v.append_range(a);
  v.insert_range(v.begin(), a);
  assert(v.size() == 6 && v.front() == 1);

  std::vector<bool> bits(std::from_range, a);
  bits.assign_range(a);
  bits.append_range(a);
  bits.insert_range(bits.begin(), a);
  assert(bits.size() == 6 && bits.front());

  std::deque<int> d(std::from_range, a);
  d.assign_range(a);
  d.append_range(a);
  d.prepend_range(a);
#ifndef SKIP_DEQUE_INSERT
  d.insert_range(d.begin(), a);
  assert(d.size() == 8);
#else
  assert(d.size() == 6);
#endif

  std::list<int> l(std::from_range, a);
  l.assign_range(a);
  l.append_range(a);
  l.prepend_range(a);
  l.insert_range(l.begin(), a);
  assert(l.size() == 8);

  std::forward_list<int> fl(std::from_range, a);
  fl.assign_range(a);
  fl.prepend_range(a);
  fl.insert_range_after(fl.before_begin(), a);
  assert(std::distance(fl.begin(), fl.end()) == 6);

  std::string s(std::from_range, c);
  s.append_range(c);
  s.assign_range(c);
  s.insert_range(s.begin(), c);
  s.replace_with_range(s.begin(), s.begin()+2, c);
  assert(s == "abab");

  std::set<int> set(std::from_range, a);
  std::multiset<int> multiset(std::from_range, a);
  std::unordered_set<int> uset(std::from_range, a);
  std::unordered_multiset<int> umultiset(std::from_range, a);
  set.insert_range(a); multiset.insert_range(a);
  uset.insert_range(a); umultiset.insert_range(a);
  assert(set.size() == 2 && uset.size() == 2 && multiset.size() == 4 && umultiset.size() == 4);

  std::map<int,int> m(std::from_range, kv);
  std::multimap<int,int> mm(std::from_range, kv);
  std::unordered_map<int,int> um(std::from_range, kv);
  std::unordered_multimap<int,int> umm(std::from_range, kv);
  m.insert_range(kv); mm.insert_range(kv);
  um.insert_range(kv); umm.insert_range(kv);
  assert(m.at(1) == 2 && um.at(3) == 4 && mm.size() == 4 && umm.size() == 4);

  std::queue<int> q(std::from_range, a);
  std::stack<int> st(std::from_range, a);
  std::priority_queue<int> pq(std::from_range, a);
  q.push_range(a); st.push_range(a); pq.push_range(a);
  assert(q.size() == 4 && st.size() == 4 && pq.size() == 4 && pq.top() == 2);
#else
  std::vector<int> v{1, 2};
  std::unordered_map<int,int> m{{1, 2}};
  m = {{2, 3}};
  assert(v.size() == 2 && m.at(2) == 3);
#endif
}
