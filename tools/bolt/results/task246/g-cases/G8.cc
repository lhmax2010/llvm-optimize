#include <unordered_set>
#include <new>
int live;
template<class T> struct counted : std::allocator<T> {
  counted() = default;
  template<class U> counted(const counted<U>&) {}
  template<class U> struct rebind { using other = counted<U>; };
  T* allocate(std::size_t n) {
    if (n > 1) throw std::bad_alloc();
    auto p = std::allocator<T>::allocate(n);
    ++live;
    return p;
  }
  void deallocate(T* p, std::size_t n) {
    --live;
    std::allocator<T>::deallocate(p,n);
  }
};
int main() {
  try {
    std::unordered_set<int,std::hash<int>,std::equal_to<int>,counted<int>> s;
    s = {9};
  } catch (const std::bad_alloc&) { return live != 0; }
  return 2;
}
