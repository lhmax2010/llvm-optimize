template<typename Container>
bool check(typename Container::value_type value)
{
  try
    {
      Container c;
      c = {value};
    }
  catch (const std::bad_alloc&)
    { return live == 0; }
  return false;
}

int main()
{
  using h = std::hash<int>;
  using eq = std::equal_to<int>;
  using a = counted<int>;
  using b = counted<std::pair<const int, int>>;
  bool ok = check<std::unordered_set<int, h, eq, a>>(9);
  ok &= check<std::unordered_multiset<int, h, eq, a>>(9);
  ok &= check<std::unordered_map<int, int, h, eq, b>>({9, 1});
  ok &= check<std::unordered_multimap<int, int, h, eq, b>>({9, 1});
  return !ok;
}
