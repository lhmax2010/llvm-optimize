#include <cstddef>
#include <iterator>
#include <memory>

struct Forward {
  typedef std::forward_iterator_tag iterator_category;
  typedef char value_type;
  typedef std::ptrdiff_t difference_type;
  typedef char* pointer;
  typedef char& reference;
  char* p;
  char& operator*() const { return *p; }
  Forward& operator++() { ++p; return *this; }
  Forward operator++(int) { Forward old = *this; ++p; return old; }
  bool operator==(Forward other) const { return p == other.p; }
  bool operator!=(Forward other) const { return !(*this == other); }
};

int main() {
  char values[3];
  Forward first = { values };
  Forward last = { values + 3 };
  std::uninitialized_fill(first, last, 'x');
  return values[0] != 'x' || values[1] != 'x' || values[2] != 'x';
}
