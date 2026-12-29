#include <vector>
#include <stdexcept>
int main() {
  try { std::vector<bool> v(std::size_t(-4), true); }
  catch (const std::length_error&) { return 0; }
  return 1;
}
