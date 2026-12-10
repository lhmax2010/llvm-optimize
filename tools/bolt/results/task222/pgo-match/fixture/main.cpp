extern "C" int left(int);
extern "C" int right(int);
extern "C" int cold(int);
extern "C" int removed(int);
volatile int salt;
volatile int result;
int main(int argc, char**) {
    for (int i = 0; i < 1000; ++i) {
        result += left(i + argc);
        result += right(i + argc);
    }
    result += cold(argc);
    result += removed(argc);
    return 0;
}
