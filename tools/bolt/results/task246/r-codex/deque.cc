#include <deque>
#include <cassert>
#include <memory>
#include <cstdio>
#if __cplusplus > 202002L
#include <sstream>
#include <ranges>
#endif
struct X {
 int n;
 static int copies,moves;
 X(int a,int b=0):n(a+b){}
 X(const X&x):n(x.n){++copies;}X(X&&x)noexcept:n(x.n){++moves;x.n=-1;}
 X&operator=(const X&x){n=x.n;++copies;return *this;}
 X&operator=(X&&x)noexcept{n=x.n;++moves;x.n=-1;return *this;}
};
int X::copies=0;int X::moves=0;
int main(){
 std::deque<X> t;for(int i=0;i<9;i++)t.emplace_back(i);
 t.insert(t.begin()+2,X(25));assert(t[2].n==25);
 t.emplace(t.end()-2,20,6);assert(t[t.size()-3].n==26);
 assert(X::copies==0);printf("rvalue+emplace copies=%d moves=%d\n",X::copies,X::moves);
 t.insert(t.begin()+2,t.back());assert(t[2].n==8&&X::copies==1);
 std::deque<std::unique_ptr<int> >u;
 for(int i=0;i<6;i++)u.emplace_back(new int(i));
 u.insert(u.begin()+2,std::unique_ptr<int>(new int(8)));
 u.emplace(u.end()-1,new int(9));assert(*u[2]==8&&*u[6]==9);
 std::deque<int>d={0,1,2};int b[]={6,7};
 d.insert(d.begin()+1,2,5);d.insert(d.end()-1,b,b+2);
 assert((d==std::deque<int>{0,5,5,1,6,7,2}));
#if __cplusplus > 202002L
 d.insert_range(d.begin()+1,b);
 std::istringstream in("8 9");
 d.insert_range(d.begin()+2,std::views::istream<int>(in));
 assert((d==std::deque<int>{0,6,8,9,7,5,5,1,6,7,2}));
#endif
}
