#include <experimental/net>
void test(std::experimental::net::ip::tcp::acceptor& a, std::error_code& ec) { a.close(ec); }
