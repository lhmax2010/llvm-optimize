from acquire import OUT
import csv
series=list(csv.DictReader((OUT/'l-series.tsv').open(),delimiter='\t'))
for label in ('l1','l1-opt','l2'):
 items=[r for r in series if r['layer']==label]
 path=label+'/0000-cover-letter.txt'
 v3=(OUT/'g3-patches'/path).read_text()
 title=v3.splitlines()[1].split('] ',1)[1]
 if label=='l1':
  body="""Apply to 0d24f8c06f5fdd7a6b87b832dc3afacf07328fb4. This series
repairs range constructors, modifiers, deduction guides and their
supporting changes to raw storage, hash tables and diagnostics.

Changes since v3

Patches 0001 and 0007 now exercise list assignment in all four
unordered containers. Patch 0002 restores the GNU++98 test option.
Patch 0003 supplies the deque helper used by single-pass insertion
and L2 patch 0043. Patch 0006 adds coverage for that fix.

Patch 0004 now includes the four non-flat map deduction tests and the
allocator constructors they require. Patch 0022 completes LWG 2713
for sets and updates the remaining allocator tests. The flat cases
remain in L2. Patch 0008 corrects the diagnostic scope after emplace_hint
and protects initializer-list assignment. Patch 0009 exposes the
allocator traits feature macro in all required container headers.

Patches 0011 and 0016 split the vector test updates. Patch 0015
preserves rvalue conversions used by single-pass packed-vector ranges.
Patch 0018 restores the ASan boundary after reallocation and tests
overlapping copies without relying on the sanitizer. Patch 0024
adapts the range parts of PR119748 for both string ABIs. Patch 0025
moves the empty deque insertion fix out of the optional series.

Compatibility and testing

Patch 0004 also affects C++17 and C++20 iterator deduction. Supplying
an allocator for the previous pair type may fail. A mapped reference
now deduces a value, so writes may cease to alias the input. Specify
the intended container type where that matters.

The fix in patch 0013 (CVE-2026-114691) is in inline functions.
All packages using std::vector<bool> must be rebuilt with the new
headers for the fix to take effect. Replacing the shared library alone
does not update code already compiled into those packages.

Set GLIBCXX_TESTSUITE_STDS to run the tests in multiple language
standards. The pre-existing experimental socket acceptor
close(error_code&) issue remains open."""
 elif label=='l1-opt':
  body="""Apply after L1 v4 and before L2 v4 if needed. L2 also applies
directly to L1 v4. PR118035 is now part of L1. The numbers in
parentheses below identify the corresponding v3 optional patches.

0001 (0002) restores block transfers for segmented deque iterators and
removes an unused variable. The generic copy is correct but slower.

0002 (0003) checks assignment to an lvalue in forward_list::assign.
The existing overload can select a deleted operator independently of
the new range modifiers.

0003 (0004) initializes bucket state in both kinds of local iterator.
Copying singular iterators exposed the problem in the original library.

0004 (0005) handles cached hashes correctly when comparing tables
with distinct stateful hashers. The old equality path was already
affected and does not depend on range insertion.

0005 (0006, originally 0029) stores the string terminator before the
length to improve optimization. This changes machine code for inlined
std::string operations. Packages relying on BOLT profiles, including
llvm, can lose profile matches. Reassess profile reuse before enabling
the optimization and regenerate profiles where necessary."""
 else:
  body=v3.split('\n\n',1)[1].split('\nPatches\n')[0].strip().replace('L1 v3','L1 v4').replace('Patch 0043 uses','Patch 0009 retains only the flat tests. The four non-flat deduction\ntests now ship in L1 patch 0004.\nPatch 0043 uses')
 text=f"From: Hao Lin <hao.lin@samsung.com>\nSubject: [PATCH v4 00/{len(items):02}] {title}\n\n{body}\n\nPatches\n\n"
 text+=''.join(f"{r['number']} {r['subject']}\n" for r in items)
 if label=='l1':text+='\nRemaining verification\n'+v3.split('\nRemaining verification\n')[1]
 (OUT/'g4-patches'/path).write_text(text)
