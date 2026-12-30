
template<typename C>
void
check_unique(C& c, std::initializer_list<typename C::value_type> values)
{
  c = values;
  VERIFY( c.size() == 2 );
  for (int k : {1, 2})
    {
      VERIFY( c.count(k) == 1 );
      auto p = c.equal_range(k);
      VERIFY( std::distance(p.first, p.second) == 1 );
      VERIFY( key(*p.first) == k );
    }
  c = {};
  VERIFY( c.empty() );
}

void
test_unique()
{
  std::unordered_set<int, collide> s;
  check_unique(s, {1, 2, 1});
  std::unordered_map<int, int, collide> m;
  check_unique(m, {{1, 10}, {2, 20}, {1, 11}});
}
