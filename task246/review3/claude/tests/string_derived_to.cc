// 0024: ranges::data() of a contiguous range of Derived converts to const Base*, so the
// new constraint selects the memcpy path although the element sizes differ.
#include <string>
#include <span>
#include <ranges>
#include <cstdio>
struct Base { int c; friend bool operator==(Base, Base) = default; friend auto operator<=>(Base, Base) = default; };
struct Derived : Base { int extra; };
template<> struct std::char_traits<Base> {
  using char_type = Base; using int_type = long; using off_type = long; using pos_type = long; using state_type = int; using comparison_category = std::strong_ordering;
  static constexpr void assign(Base& a, const Base& b) { a = b; }
  static constexpr bool eq(Base a, Base b) { return a.c == b.c; }
  static constexpr bool lt(Base a, Base b) { return a.c < b.c; }
  static constexpr int compare(const Base* a, const Base* b, size_t n) { for (; n--; ++a, ++b) if (a->c != b->c) return a->c < b->c ? -1 : 1; return 0; }
  static constexpr size_t length(const Base* p) { size_t n = 0; while (p[n].c) ++n; return n; }
  static constexpr const Base* find(const Base* p, size_t n, const Base& x) { for (; n--; ++p) if (p->c == x.c) return p; return nullptr; }
  static constexpr Base* move(Base* d, const Base* s, size_t n) { return (Base*)__builtin_memmove(d, s, n * sizeof(Base)); }
  static constexpr Base* copy(Base* d, const Base* s, size_t n) { return (Base*)__builtin_memcpy(d, s, n * sizeof(Base)); }
  static constexpr Base* assign(Base* d, size_t n, Base c) { for (size_t i = 0; i < n; ++i) d[i] = c; return d; }
  static constexpr Base to_char_type(long i) { return {(int)i}; } static constexpr long to_int_type(Base b) { return b.c; }
  static constexpr bool eq_int_type(long a, long b) { return a == b; } static constexpr long eof() { return -1; } static constexpr long not_eof(long i) { return i; }
};
int main() { { Derived q[2] = {{{1}, 100}, {{2}, 200}}; auto z = std::span(q) | std::ranges::to<std::basic_string<Base>>(); std::printf("ranges::to %d %d\n", z[0].c, z[1].c); return !(z[0].c==1 && z[1].c==2); }
}
