// Compile separately with -DHEADER='<vector>' and -DHEADER='<string>'.
#include HEADER
#ifndef __cpp_lib_allocator_traits_is_always_equal
#error "allocator_traits_is_always_equal missing"
#elif __cpp_lib_allocator_traits_is_always_equal != 201411L
#error "unexpected allocator_traits_is_always_equal"
#endif
#ifdef __glibcxx_want_algorithm_default_value_type
#error "request macro leaked"
#endif
int main() {}
