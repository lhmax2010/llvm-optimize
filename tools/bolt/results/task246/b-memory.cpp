#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <gnu/libc-version.h>
#include <malloc.h>
#include <new>
#include <string>
#include <vector>

struct Event {
  bool allocation;
  std::size_t request;
  std::size_t usable;
  std::size_t live;
};

static Event events[128];
static std::size_t used, live;
static bool tracing;

static void record(Event event) {
  if (used == sizeof(events) / sizeof(events[0])) std::abort();
  events[used++] = event;
}

void* operator new(std::size_t bytes) {
  void* p = std::malloc(bytes ? bytes : 1);
  if (!p) throw std::bad_alloc{};
  if (tracing) {
    const auto usable = malloc_usable_size(p);
    live += usable;
    record({true, bytes, usable, live});
  }
  return p;
}

void operator delete(void* p) noexcept {
  if (p && tracing) {
    const auto usable = malloc_usable_size(p);
    if (usable > live) std::abort();
    live -= usable;
    record({false, 0, usable, live});
  }
  std::free(p);
}

void operator delete(void* p, std::size_t) noexcept { ::operator delete(p); }

template<typename Container>
void measure(const char* name) {
  using T = typename Container::value_type;
  static_assert(4096 % sizeof(T) == 0);
  used = live = 0;
  tracing = true;
  Container items;
  const auto start = items.capacity();
  for (std::size_t i = 0; i < 4096 / sizeof(T); ++i)
    items.push_back(static_cast<T>('x'));
  tracing = false;
  std::size_t count = 0, requested = 0, usable = 0, peak = 0;
  for (std::size_t i = 0; i < used; ++i) {
    const auto& e = events[i];
    if (e.allocation) {
      ++count;
      requested += e.request;
      usable += e.usable;
    }
    if (e.live > peak) peak = e.live;
    std::printf("EVENT,%s,%zu,%s,%zu,%zu,%zu\n",
                name, i + 1, e.allocation ? "new" : "delete",
                e.request, e.usable, e.live);
  }
  std::printf("SUMMARY,%s,%zu,%zu,%zu,%zu,%zu,%zu,%zu,%zu,%zu\n",
              name, items.size() * sizeof(T), start, items.capacity(), count,
              requested, usable, peak, live, live ? live + sizeof(std::size_t) : 0);
}

int main() {
  // The single-thread glibc arena uses normal chunks when mmap is disabled.
  if (!mallopt(M_MMAP_MAX, 0)) return 2;
  std::printf("RUNTIME,glibc,%s,word,%zu,cxx,%ld\n",
              gnu_get_libc_version(), sizeof(std::size_t), __cplusplus);
  measure<std::vector<char>>("vector<char>");
  measure<std::vector<int>>("vector<int>");
  measure<std::string>("string");
}
