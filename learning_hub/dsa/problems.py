"""Problem bank for the DSA section.

Each problem carries its statement, hints, a reference solution and the test
cases used to judge a submission. ``arg_types`` / ``ret_type`` tell the runner
to convert plain lists into linked lists or binary trees before calling the
function. ``compare`` selects how the returned value is checked:

* ``exact``            - plain equality
* ``unordered``        - same items, any order
* ``unordered_nested`` - same groups, any order inside and between groups
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

TOPICS = [
    "Arrays",
    "Hashing",
    "Two Pointers",
    "Sliding Window",
    "Stack",
    "Binary Search",
    "Linked List",
    "Trees",
    "Graphs",
    "Heaps",
    "Dynamic Programming",
    "Backtracking",
]

DIFFICULTIES = ["Easy", "Medium", "Hard"]


@dataclass(frozen=True)
class Problem:
    id: str
    title: str
    topic: str
    difficulty: str
    statement: str
    function: str
    starter: str
    hints: list[str]
    solution: str
    complexity: str
    tests: list[tuple[list[Any], Any]]
    compare: str = "exact"
    arg_types: list[str] = field(default_factory=list)
    ret_type: str = ""

    def summary(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "topic": self.topic,
            "difficulty": self.difficulty,
        }

    def public(self) -> dict[str, Any]:
        """Everything the UI needs before the user asks for the solution."""
        example_args, example_out = self.tests[0]
        return {
            **self.summary(),
            "statement": self.statement,
            "function": self.function,
            "starter": self.starter,
            "hints": self.hints,
            "example": {"args": example_args, "expected": example_out},
            "test_count": len(self.tests),
        }


def _p(**kw: Any) -> Problem:
    kw["starter"] = kw["starter"].strip("\n") + "\n"
    kw["solution"] = kw["solution"].strip("\n") + "\n"
    return Problem(**kw)


PROBLEMS: list[Problem] = [
    # ------------------------------------------------------------- Arrays
    _p(
        id="best-time-to-buy-and-sell-stock",
        title="Best Time to Buy and Sell Stock",
        topic="Arrays",
        difficulty="Easy",
        statement=(
            "Given daily prices, return the largest profit from buying on one day and "
            "selling on a later day. Return 0 if no profit is possible."
        ),
        function="max_profit",
        starter="def max_profit(prices):\n    pass",
        hints=[
            "You only need the cheapest price seen so far.",
            "At each day, the best sale is today's price minus that minimum.",
        ],
        solution="""
def max_profit(prices):
    best, lowest = 0, float("inf")
    for price in prices:
        lowest = min(lowest, price)
        best = max(best, price - lowest)
    return best
""",
        complexity="O(n) time, O(1) space: one pass tracking the running minimum.",
        tests=[
            ([[7, 1, 5, 3, 6, 4]], 5),
            ([[7, 6, 4, 3, 1]], 0),
            ([[]], 0),
            ([[2, 4, 1]], 2),
            ([[3, 3, 3]], 0),
        ],
    ),
    _p(
        id="product-of-array-except-self",
        title="Product of Array Except Self",
        topic="Arrays",
        difficulty="Medium",
        statement=(
            "Return a list where element i is the product of every number in nums except nums[i]. Do not use division."
        ),
        function="product_except_self",
        starter="def product_except_self(nums):\n    pass",
        hints=[
            "The answer for i is (product of everything left of i) * (product of everything right of i).",
            "Fill prefix products in one pass, then multiply by a running suffix product going backwards.",
        ],
        solution="""
def product_except_self(nums):
    out = [1] * len(nums)
    for i in range(1, len(nums)):
        out[i] = out[i - 1] * nums[i - 1]
    suffix = 1
    for i in range(len(nums) - 1, -1, -1):
        out[i] *= suffix
        suffix *= nums[i]
    return out
""",
        complexity="O(n) time, O(1) extra space besides the output.",
        tests=[
            ([[1, 2, 3, 4]], [24, 12, 8, 6]),
            ([[-1, 1, 0, -3, 3]], [0, 0, 9, 0, 0]),
            ([[5]], [1]),
            ([[0, 0]], [0, 0]),
            ([[2, 3]], [3, 2]),
        ],
    ),
    _p(
        id="maximum-subarray",
        title="Maximum Subarray",
        topic="Arrays",
        difficulty="Medium",
        statement="Return the largest sum of any non-empty contiguous subarray of nums.",
        function="max_subarray",
        starter="def max_subarray(nums):\n    pass",
        hints=[
            "A running sum that has gone negative can never help what comes after it.",
            "Kadane: current = max(x, current + x).",
        ],
        solution="""
def max_subarray(nums):
    best = current = nums[0]
    for x in nums[1:]:
        current = max(x, current + x)
        best = max(best, current)
    return best
""",
        complexity="O(n) time, O(1) space (Kadane's algorithm).",
        tests=[
            ([[-2, 1, -3, 4, -1, 2, 1, -5, 4]], 6),
            ([[1]], 1),
            ([[-3, -1, -2]], -1),
            ([[5, 4, -1, 7, 8]], 23),
        ],
    ),
    _p(
        id="merge-intervals",
        title="Merge Intervals",
        topic="Arrays",
        difficulty="Medium",
        statement=(
            "Given a list of [start, end] intervals, merge all overlapping intervals and "
            "return them sorted by start. Intervals that touch ([1,4] and [4,5]) overlap."
        ),
        function="merge_intervals",
        starter="def merge_intervals(intervals):\n    pass",
        hints=[
            "Sort by start; then an interval can only overlap the last merged one.",
            "Extend the last interval's end with max(), otherwise append a new one.",
        ],
        solution="""
def merge_intervals(intervals):
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged
""",
        complexity="O(n log n) time for the sort, O(n) space for the output.",
        tests=[
            ([[[1, 3], [2, 6], [8, 10], [15, 18]]], [[1, 6], [8, 10], [15, 18]]),
            ([[[1, 4], [4, 5]]], [[1, 5]]),
            ([[]], []),
            ([[[1, 10], [2, 3], [4, 5]]], [[1, 10]]),
            ([[[5, 6], [1, 2]]], [[1, 2], [5, 6]]),
        ],
    ),
    # ------------------------------------------------------------ Hashing
    _p(
        id="two-sum",
        title="Two Sum",
        topic="Hashing",
        difficulty="Easy",
        statement=(
            "Return the indices [i, j] (i < j) of the two numbers in nums that add up to "
            "target. Exactly one answer exists."
        ),
        function="two_sum",
        starter="def two_sum(nums, target):\n    pass",
        hints=[
            "For each number you know exactly which partner you need: target - x.",
            "Store value -> index in a dict as you scan, and look the partner up in O(1).",
        ],
        solution="""
def two_sum(nums, target):
    seen = {}
    for i, x in enumerate(nums):
        if target - x in seen:
            return [seen[target - x], i]
        seen[x] = i
    return []
""",
        complexity="O(n) time, O(n) space for the value-to-index map.",
        tests=[
            ([[2, 7, 11, 15], 9], [0, 1]),
            ([[3, 2, 4], 6], [1, 2]),
            ([[3, 3], 6], [0, 1]),
            ([[-1, -2, -3, -4, -5], -8], [2, 4]),
        ],
    ),
    _p(
        id="group-anagrams",
        title="Group Anagrams",
        topic="Hashing",
        difficulty="Medium",
        statement="Group the words that are anagrams of each other. Any order is accepted.",
        function="group_anagrams",
        starter="def group_anagrams(words):\n    pass",
        hints=[
            "Anagrams share a canonical form.",
            "Use the sorted letters (or a 26-count tuple) as the dict key.",
        ],
        solution="""
def group_anagrams(words):
    groups = {}
    for word in words:
        groups.setdefault("".join(sorted(word)), []).append(word)
    return list(groups.values())
""",
        complexity="O(n * k log k) time for n words of length k, O(n * k) space.",
        compare="unordered_nested",
        tests=[
            (
                [["eat", "tea", "tan", "ate", "nat", "bat"]],
                [["bat"], ["nat", "tan"], ["ate", "eat", "tea"]],
            ),
            ([[""]], [[""]]),
            ([["a"]], [["a"]]),
            ([["ab", "ba", "ab"]], [["ab", "ba", "ab"]]),
        ],
    ),
    _p(
        id="longest-consecutive-sequence",
        title="Longest Consecutive Sequence",
        topic="Hashing",
        difficulty="Medium",
        statement=(
            "Return the length of the longest run of consecutive integers in nums, "
            "in O(n) time. The numbers are unsorted and may repeat."
        ),
        function="longest_consecutive",
        starter="def longest_consecutive(nums):\n    pass",
        hints=[
            "Put everything in a set so membership checks are O(1).",
            "Only start counting from x when x - 1 is absent, so each run is walked once.",
        ],
        solution="""
def longest_consecutive(nums):
    values = set(nums)
    best = 0
    for x in values:
        if x - 1 not in values:
            length = 1
            while x + length in values:
                length += 1
            best = max(best, length)
    return best
""",
        complexity="O(n) time, O(n) space: every run is only walked from its first element.",
        tests=[
            ([[100, 4, 200, 1, 3, 2]], 4),
            ([[0, 3, 7, 2, 5, 8, 4, 6, 0, 1]], 9),
            ([[]], 0),
            ([[1, 1, 1]], 1),
            ([[-1, 0, 1, 5]], 3),
        ],
    ),
    _p(
        id="top-k-frequent-elements",
        title="Top K Frequent Elements",
        topic="Hashing",
        difficulty="Medium",
        statement="Return the k most frequent values in nums, in any order. The answer is unique.",
        function="top_k_frequent",
        starter="def top_k_frequent(nums, k):\n    pass",
        hints=[
            "Count first.",
            "A frequency can be at most n, so bucket values by count instead of sorting.",
        ],
        solution="""
def top_k_frequent(nums, k):
    counts = {}
    for x in nums:
        counts[x] = counts.get(x, 0) + 1
    buckets = [[] for _ in range(len(nums) + 1)]
    for value, count in counts.items():
        buckets[count].append(value)
    out = []
    for bucket in reversed(buckets):
        for value in bucket:
            out.append(value)
            if len(out) == k:
                return out
    return out
""",
        complexity="O(n) time and space with bucket sort (a heap gives O(n log k)).",
        compare="unordered",
        tests=[
            ([[1, 1, 1, 2, 2, 3], 2], [1, 2]),
            ([[1], 1], [1]),
            ([[4, 4, 5, 5, 5, 6], 1], [5]),
            ([[-1, -1, 2, 2, 2, 3, 3, 3, 3], 2], [3, 2]),
        ],
    ),
    # ------------------------------------------------------- Two Pointers
    _p(
        id="valid-palindrome",
        title="Valid Palindrome",
        topic="Two Pointers",
        difficulty="Easy",
        statement=(
            "Return True if s reads the same forwards and backwards after lower-casing "
            "and dropping every non-alphanumeric character."
        ),
        function="is_palindrome",
        starter="def is_palindrome(s):\n    pass",
        hints=[
            "Walk one pointer from each end.",
            "Skip characters that are not alphanumeric before comparing.",
        ],
        solution="""
def is_palindrome(s):
    i, j = 0, len(s) - 1
    while i < j:
        if not s[i].isalnum():
            i += 1
        elif not s[j].isalnum():
            j -= 1
        elif s[i].lower() != s[j].lower():
            return False
        else:
            i, j = i + 1, j - 1
    return True
""",
        complexity="O(n) time, O(1) space.",
        tests=[
            (["A man, a plan, a canal: Panama"], True),
            (["race a car"], False),
            ([" "], True),
            (["0P"], False),
            (["ab_a"], True),
        ],
    ),
    _p(
        id="three-sum",
        title="3Sum",
        topic="Two Pointers",
        difficulty="Medium",
        statement=(
            "Return all unique triplets of values in nums that sum to zero. "
            "Triplets and the values inside them may be in any order."
        ),
        function="three_sum",
        starter="def three_sum(nums):\n    pass",
        hints=[
            "Sort, then fix the first value and solve two-sum on the rest with two pointers.",
            "Skip equal neighbours for the fixed value and after each hit to avoid duplicates.",
        ],
        solution="""
def three_sum(nums):
    nums = sorted(nums)
    out = []
    for i in range(len(nums) - 2):
        if i and nums[i] == nums[i - 1]:
            continue
        lo, hi = i + 1, len(nums) - 1
        while lo < hi:
            total = nums[i] + nums[lo] + nums[hi]
            if total < 0:
                lo += 1
            elif total > 0:
                hi -= 1
            else:
                out.append([nums[i], nums[lo], nums[hi]])
                lo += 1
                while lo < hi and nums[lo] == nums[lo - 1]:
                    lo += 1
    return out
""",
        complexity="O(n^2) time, O(1) extra space besides sorting and the output.",
        compare="unordered_nested",
        tests=[
            ([[-1, 0, 1, 2, -1, -4]], [[-1, -1, 2], [-1, 0, 1]]),
            ([[0, 1, 1]], []),
            ([[0, 0, 0, 0]], [[0, 0, 0]]),
            ([[-2, 0, 1, 1, 2]], [[-2, 0, 2], [-2, 1, 1]]),
        ],
    ),
    _p(
        id="container-with-most-water",
        title="Container With Most Water",
        topic="Two Pointers",
        difficulty="Medium",
        statement=(
            "heights[i] is the height of a vertical line at x = i. Pick two lines that, "
            "with the x-axis, hold the most water and return that area."
        ),
        function="max_area",
        starter="def max_area(heights):\n    pass",
        hints=[
            "Start with the widest container.",
            "Moving the taller side inward can never help; always move the shorter one.",
        ],
        solution="""
def max_area(heights):
    lo, hi, best = 0, len(heights) - 1, 0
    while lo < hi:
        best = max(best, (hi - lo) * min(heights[lo], heights[hi]))
        if heights[lo] < heights[hi]:
            lo += 1
        else:
            hi -= 1
    return best
""",
        complexity="O(n) time, O(1) space.",
        tests=[
            ([[1, 8, 6, 2, 5, 4, 8, 3, 7]], 49),
            ([[1, 1]], 1),
            ([[4, 3, 2, 1, 4]], 16),
            ([[1, 2, 1]], 2),
        ],
    ),
    # ----------------------------------------------------- Sliding Window
    _p(
        id="longest-substring-without-repeating-characters",
        title="Longest Substring Without Repeating Characters",
        topic="Sliding Window",
        difficulty="Medium",
        statement="Return the length of the longest substring of s with no repeated character.",
        function="length_of_longest_substring",
        starter="def length_of_longest_substring(s):\n    pass",
        hints=[
            "Grow a window to the right; shrink from the left when a repeat appears.",
            "Remember the last index of each character so the left edge can jump.",
        ],
        solution="""
def length_of_longest_substring(s):
    last = {}
    best = start = 0
    for i, ch in enumerate(s):
        if ch in last and last[ch] >= start:
            start = last[ch] + 1
        last[ch] = i
        best = max(best, i - start + 1)
    return best
""",
        complexity="O(n) time, O(min(n, alphabet)) space.",
        tests=[
            (["abcabcbb"], 3),
            (["bbbbb"], 1),
            (["pwwkew"], 3),
            ([""], 0),
            (["abba"], 2),
        ],
    ),
    _p(
        id="minimum-window-substring",
        title="Minimum Window Substring",
        topic="Sliding Window",
        difficulty="Hard",
        statement=(
            "Return the shortest substring of s that contains every character of t "
            "(with multiplicity). Return an empty string if there is none. The answer is unique."
        ),
        function="min_window",
        starter="def min_window(s, t):\n    pass",
        hints=[
            "Track how many characters of t are still missing from the window.",
            "Expand right until nothing is missing, then shrink left while the window stays valid.",
        ],
        solution="""
def min_window(s, t):
    need = {}
    for ch in t:
        need[ch] = need.get(ch, 0) + 1
    missing = len(t)
    best = (0, float("inf"))
    left = 0
    for right, ch in enumerate(s):
        if need.get(ch, 0) > 0:
            missing -= 1
        need[ch] = need.get(ch, 0) - 1
        while missing == 0:
            if right - left < best[1] - best[0]:
                best = (left, right)
            need[s[left]] += 1
            if need[s[left]] > 0:
                missing += 1
            left += 1
    return "" if best[1] == float("inf") else s[best[0] : best[1] + 1]
""",
        complexity="O(|s| + |t|) time, O(alphabet) space.",
        tests=[
            (["ADOBECODEBANC", "ABC"], "BANC"),
            (["a", "a"], "a"),
            (["a", "aa"], ""),
            (["aaflslflsldkalskaaa", "aaa"], "aaa"),
        ],
    ),
    # -------------------------------------------------------------- Stack
    _p(
        id="valid-parentheses",
        title="Valid Parentheses",
        topic="Stack",
        difficulty="Easy",
        statement=(
            "s contains only the characters ()[]{}. Return True if every bracket is "
            "closed by the same type in the correct order."
        ),
        function="is_valid",
        starter="def is_valid(s):\n    pass",
        hints=[
            "The most recently opened bracket must be closed first: a stack.",
            "Do not forget a leftover opener or a closer with an empty stack.",
        ],
        solution="""
def is_valid(s):
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    for ch in s:
        if ch in pairs:
            if not stack or stack.pop() != pairs[ch]:
                return False
        else:
            stack.append(ch)
    return not stack
""",
        complexity="O(n) time, O(n) space.",
        tests=[
            (["()"], True),
            (["()[]{}"], True),
            (["(]"], False),
            (["([)]"], False),
            (["(("], False),
            (["]"], False),
            ([""], True),
        ],
    ),
    _p(
        id="daily-temperatures",
        title="Daily Temperatures",
        topic="Stack",
        difficulty="Medium",
        statement=(
            "For each day return how many days you must wait for a warmer temperature, or 0 if there is no such day."
        ),
        function="daily_temperatures",
        starter="def daily_temperatures(temps):\n    pass",
        hints=[
            "Keep a stack of days still waiting for a warmer day.",
            "The stack stays in decreasing temperature order; pop every day today resolves.",
        ],
        solution="""
def daily_temperatures(temps):
    out = [0] * len(temps)
    stack = []
    for i, t in enumerate(temps):
        while stack and temps[stack[-1]] < t:
            j = stack.pop()
            out[j] = i - j
        stack.append(i)
    return out
""",
        complexity="O(n) time (each index is pushed and popped once), O(n) space.",
        tests=[
            ([[73, 74, 75, 71, 69, 72, 76, 73]], [1, 1, 4, 2, 1, 1, 0, 0]),
            ([[30, 40, 50, 60]], [1, 1, 1, 0]),
            ([[30, 30, 30]], [0, 0, 0]),
            ([[]], []),
        ],
    ),
    _p(
        id="evaluate-reverse-polish-notation",
        title="Evaluate Reverse Polish Notation",
        topic="Stack",
        difficulty="Medium",
        statement=(
            "Evaluate an expression given as a list of tokens in Reverse Polish Notation. "
            "Operators are + - * /. Division truncates toward zero."
        ),
        function="eval_rpn",
        starter="def eval_rpn(tokens):\n    pass",
        hints=[
            "Push numbers; on an operator pop two operands (right one first).",
            "int(a / b) truncates toward zero, unlike a // b.",
        ],
        solution="""
def eval_rpn(tokens):
    stack = []
    for token in tokens:
        if token in "+-*/" and len(token) == 1:
            b, a = stack.pop(), stack.pop()
            if token == "+":
                stack.append(a + b)
            elif token == "-":
                stack.append(a - b)
            elif token == "*":
                stack.append(a * b)
            else:
                stack.append(int(a / b))
        else:
            stack.append(int(token))
    return stack[0]
""",
        complexity="O(n) time, O(n) space.",
        tests=[
            ([["2", "1", "+", "3", "*"]], 9),
            ([["4", "13", "5", "/", "+"]], 6),
            ([["10", "6", "9", "3", "+", "-11", "*", "/", "*", "17", "+", "5", "+"]], 22),
            ([["7", "-2", "/"]], -3),
            ([["42"]], 42),
        ],
    ),
    # ------------------------------------------------------ Binary Search
    _p(
        id="binary-search",
        title="Binary Search",
        topic="Binary Search",
        difficulty="Easy",
        statement="Return the index of target in the sorted list nums, or -1 if it is absent.",
        function="search",
        starter="def search(nums, target):\n    pass",
        hints=[
            "Keep an inclusive [lo, hi] range and halve it every step.",
            "Loop while lo <= hi so a single remaining element is still checked.",
        ],
        solution="""
def search(nums, target):
    lo, hi = 0, len(nums) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if nums[mid] == target:
            return mid
        if nums[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1
""",
        complexity="O(log n) time, O(1) space.",
        tests=[
            ([[-1, 0, 3, 5, 9, 12], 9], 4),
            ([[-1, 0, 3, 5, 9, 12], 2], -1),
            ([[], 1], -1),
            ([[5], 5], 0),
            ([[1, 3], 3], 1),
        ],
    ),
    _p(
        id="search-in-rotated-sorted-array",
        title="Search in Rotated Sorted Array",
        topic="Binary Search",
        difficulty="Medium",
        statement=(
            "nums is a sorted list of distinct values rotated at an unknown pivot. "
            "Return the index of target in O(log n), or -1."
        ),
        function="search_rotated",
        starter="def search_rotated(nums, target):\n    pass",
        hints=[
            "At any midpoint, at least one half is properly sorted.",
            "Check whether target lies inside the sorted half; otherwise go to the other half.",
        ],
        solution="""
def search_rotated(nums, target):
    lo, hi = 0, len(nums) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if nums[mid] == target:
            return mid
        if nums[lo] <= nums[mid]:
            if nums[lo] <= target < nums[mid]:
                hi = mid - 1
            else:
                lo = mid + 1
        elif nums[mid] < target <= nums[hi]:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1
""",
        complexity="O(log n) time, O(1) space.",
        tests=[
            ([[4, 5, 6, 7, 0, 1, 2], 0], 4),
            ([[4, 5, 6, 7, 0, 1, 2], 3], -1),
            ([[1], 0], -1),
            ([[3, 1], 1], 1),
            ([[5, 1, 3], 5], 0),
        ],
    ),
    _p(
        id="koko-eating-bananas",
        title="Koko Eating Bananas",
        topic="Binary Search",
        difficulty="Medium",
        statement=(
            "Koko eats at most k bananas per hour from a single pile (an unfinished hour "
            "is wasted). Return the smallest integer k that finishes all piles within h hours."
        ),
        function="min_eating_speed",
        starter="def min_eating_speed(piles, h):\n    pass",
        hints=[
            "If speed k works, every faster speed works too: binary search on the answer.",
            "Hours needed for a pile is ceil(pile / k).",
        ],
        solution="""
def min_eating_speed(piles, h):
    lo, hi = 1, max(piles)
    while lo < hi:
        mid = (lo + hi) // 2
        hours = sum((pile + mid - 1) // mid for pile in piles)
        if hours <= h:
            hi = mid
        else:
            lo = mid + 1
    return lo
""",
        complexity="O(n log max(piles)) time, O(1) space.",
        tests=[
            ([[3, 6, 7, 11], 8], 4),
            ([[30, 11, 23, 4, 20], 5], 30),
            ([[30, 11, 23, 4, 20], 6], 23),
            ([[1], 1], 1),
            ([[1000000000], 2], 500000000),
        ],
    ),
    # -------------------------------------------------------- Linked List
    _p(
        id="reverse-linked-list",
        title="Reverse Linked List",
        topic="Linked List",
        difficulty="Easy",
        statement=(
            "Reverse a singly linked list and return its new head. Nodes are ListNode "
            "objects with .val and .next; head is None for an empty list."
        ),
        function="reverse_list",
        starter="def reverse_list(head):\n    # head is a ListNode (val, next) or None\n    pass",
        hints=[
            "Walk the list once, pointing each node back at the previous one.",
            "Save node.next before overwriting it.",
        ],
        solution="""
def reverse_list(head):
    prev = None
    while head:
        head.next, prev, head = prev, head, head.next
    return prev
""",
        complexity="O(n) time, O(1) space.",
        arg_types=["linked_list"],
        ret_type="linked_list",
        tests=[
            ([[1, 2, 3, 4, 5]], [5, 4, 3, 2, 1]),
            ([[1, 2]], [2, 1]),
            ([[]], []),
            ([[7]], [7]),
        ],
    ),
    _p(
        id="merge-two-sorted-lists",
        title="Merge Two Sorted Lists",
        topic="Linked List",
        difficulty="Easy",
        statement="Merge two sorted linked lists into one sorted list and return its head.",
        function="merge_two_lists",
        starter="def merge_two_lists(a, b):\n    # a and b are ListNode (val, next) or None\n    pass",
        hints=[
            "A dummy head removes the special case for the first node.",
            "When one list runs out, attach the rest of the other.",
        ],
        solution="""
def merge_two_lists(a, b):
    dummy = tail = ListNode()
    while a and b:
        if a.val <= b.val:
            tail.next, a = a, a.next
        else:
            tail.next, b = b, b.next
        tail = tail.next
    tail.next = a or b
    return dummy.next
""",
        complexity="O(n + m) time, O(1) extra space.",
        arg_types=["linked_list", "linked_list"],
        ret_type="linked_list",
        tests=[
            ([[1, 2, 4], [1, 3, 4]], [1, 1, 2, 3, 4, 4]),
            ([[], []], []),
            ([[], [0]], [0]),
            ([[5], [1, 2, 3]], [1, 2, 3, 5]),
        ],
    ),
    _p(
        id="remove-nth-node-from-end",
        title="Remove Nth Node From End of List",
        topic="Linked List",
        difficulty="Medium",
        statement=("Remove the n-th node from the end of a linked list (n is 1-based and valid) and return the head."),
        function="remove_nth_from_end",
        starter="def remove_nth_from_end(head, n):\n    pass",
        hints=[
            "Move a fast pointer n steps ahead, then advance both until fast hits the end.",
            "A dummy node before head handles removing the first node.",
        ],
        solution="""
def remove_nth_from_end(head, n):
    dummy = ListNode(0, head)
    slow = fast = dummy
    for _ in range(n):
        fast = fast.next
    while fast.next:
        slow, fast = slow.next, fast.next
    slow.next = slow.next.next
    return dummy.next
""",
        complexity="O(n) time in one pass, O(1) space.",
        arg_types=["linked_list", ""],
        ret_type="linked_list",
        tests=[
            ([[1, 2, 3, 4, 5], 2], [1, 2, 3, 5]),
            ([[1], 1], []),
            ([[1, 2], 1], [1]),
            ([[1, 2], 2], [2]),
        ],
    ),
    # -------------------------------------------------------------- Trees
    _p(
        id="maximum-depth-of-binary-tree",
        title="Maximum Depth of Binary Tree",
        topic="Trees",
        difficulty="Easy",
        statement=(
            "Return the number of nodes on the longest root-to-leaf path. Nodes are "
            "TreeNode objects with .val, .left and .right; root is None for an empty tree."
        ),
        function="max_depth",
        starter="def max_depth(root):\n    # root is a TreeNode (val, left, right) or None\n    pass",
        hints=["The depth of a tree is 1 + the deeper of its two subtrees."],
        solution="""
def max_depth(root):
    if not root:
        return 0
    return 1 + max(max_depth(root.left), max_depth(root.right))
""",
        complexity="O(n) time, O(h) recursion space for a tree of height h.",
        arg_types=["tree"],
        tests=[
            ([[3, 9, 20, None, None, 15, 7]], 3),
            ([[1, None, 2]], 2),
            ([[]], 0),
            ([[1]], 1),
        ],
    ),
    _p(
        id="binary-tree-level-order-traversal",
        title="Binary Tree Level Order Traversal",
        topic="Trees",
        difficulty="Medium",
        statement="Return the node values level by level, left to right, as a list of lists.",
        function="level_order",
        starter="def level_order(root):\n    pass",
        hints=[
            "Breadth-first search with a queue.",
            "Process exactly len(queue) nodes per iteration to keep levels separate.",
        ],
        solution="""
def level_order(root):
    out, level = [], [root] if root else []
    while level:
        out.append([node.val for node in level])
        level = [child for node in level for child in (node.left, node.right) if child]
    return out
""",
        complexity="O(n) time, O(w) space for the widest level.",
        arg_types=["tree"],
        tests=[
            ([[3, 9, 20, None, None, 15, 7]], [[3], [9, 20], [15, 7]]),
            ([[1]], [[1]]),
            ([[]], []),
            ([[1, 2, None, 3]], [[1], [2], [3]]),
        ],
    ),
    _p(
        id="validate-binary-search-tree",
        title="Validate Binary Search Tree",
        topic="Trees",
        difficulty="Medium",
        statement=(
            "Return True if the tree is a valid BST: every node is strictly greater than "
            "everything in its left subtree and strictly less than everything in its right."
        ),
        function="is_valid_bst",
        starter="def is_valid_bst(root):\n    pass",
        hints=[
            "Comparing a node only with its children is not enough.",
            "Pass an allowed (low, high) range down the recursion.",
        ],
        solution="""
def is_valid_bst(root, low=float("-inf"), high=float("inf")):
    if not root:
        return True
    if not low < root.val < high:
        return False
    return is_valid_bst(root.left, low, root.val) and is_valid_bst(root.right, root.val, high)
""",
        complexity="O(n) time, O(h) space.",
        arg_types=["tree"],
        tests=[
            ([[2, 1, 3]], True),
            ([[5, 1, 4, None, None, 3, 6]], False),
            ([[5, 4, 6, None, None, 3, 7]], False),
            ([[1, 1]], False),
            ([[]], True),
        ],
    ),
    _p(
        id="invert-binary-tree",
        title="Invert Binary Tree",
        topic="Trees",
        difficulty="Easy",
        statement="Mirror the tree (swap every node's left and right child) and return its root.",
        function="invert_tree",
        starter="def invert_tree(root):\n    pass",
        hints=["Swap the children, then invert each subtree."],
        solution="""
def invert_tree(root):
    if root:
        root.left, root.right = invert_tree(root.right), invert_tree(root.left)
    return root
""",
        complexity="O(n) time, O(h) space.",
        arg_types=["tree"],
        ret_type="tree",
        tests=[
            ([[4, 2, 7, 1, 3, 6, 9]], [4, 7, 2, 9, 6, 3, 1]),
            ([[2, 1, 3]], [2, 3, 1]),
            ([[]], []),
            ([[1, 2]], [1, None, 2]),
        ],
    ),
    # ------------------------------------------------------------- Graphs
    _p(
        id="number-of-islands",
        title="Number of Islands",
        topic="Graphs",
        difficulty="Medium",
        statement=(
            'grid is a list of rows of "1" (land) and "0" (water). Count the islands: '
            "groups of land connected horizontally or vertically."
        ),
        function="num_islands",
        starter="def num_islands(grid):\n    pass",
        hints=[
            "Each unvisited land cell starts a new island.",
            "Flood-fill from it (DFS or BFS) and mark everything reached as visited.",
        ],
        solution="""
def num_islands(grid):
    if not grid:
        return 0
    rows, cols = len(grid), len(grid[0])
    seen = set()
    count = 0
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] != "1" or (r, c) in seen:
                continue
            count += 1
            stack = [(r, c)]
            seen.add((r, c))
            while stack:
                y, x = stack.pop()
                for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if (
                        0 <= ny < rows
                        and 0 <= nx < cols
                        and grid[ny][nx] == "1"
                        and (ny, nx) not in seen
                    ):
                        seen.add((ny, nx))
                        stack.append((ny, nx))
    return count
""",
        complexity="O(rows * cols) time and space.",
        tests=[
            (
                [
                    [
                        ["1", "1", "0", "0", "0"],
                        ["1", "1", "0", "0", "0"],
                        ["0", "0", "1", "0", "0"],
                        ["0", "0", "0", "1", "1"],
                    ]
                ],
                3,
            ),
            ([[["1", "1"], ["1", "1"]]], 1),
            ([[["0"]]], 0),
            ([[]], 0),
            ([[["1", "0", "1"], ["0", "1", "0"], ["1", "0", "1"]]], 5),
        ],
    ),
    _p(
        id="course-schedule",
        title="Course Schedule",
        topic="Graphs",
        difficulty="Medium",
        statement=(
            "There are n courses numbered 0..n-1. prerequisites[i] = [a, b] means b must be "
            "taken before a. Return True if all courses can be finished."
        ),
        function="can_finish",
        starter="def can_finish(n, prerequisites):\n    pass",
        hints=[
            "This asks whether a directed graph has a cycle.",
            "Kahn's algorithm: repeatedly take courses with no remaining prerequisites.",
        ],
        solution="""
def can_finish(n, prerequisites):
    graph = [[] for _ in range(n)]
    indegree = [0] * n
    for course, before in prerequisites:
        graph[before].append(course)
        indegree[course] += 1
    ready = [i for i in range(n) if indegree[i] == 0]
    done = 0
    while ready:
        node = ready.pop()
        done += 1
        for nxt in graph[node]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                ready.append(nxt)
    return done == n
""",
        complexity="O(V + E) time and space (topological sort).",
        tests=[
            ([2, [[1, 0]]], True),
            ([2, [[1, 0], [0, 1]]], False),
            ([1, []], True),
            ([4, [[1, 0], [2, 1], [3, 2], [1, 3]]], False),
            ([5, [[1, 0], [2, 0], [3, 1], [3, 2]]], True),
        ],
    ),
    _p(
        id="network-delay-time",
        title="Network Delay Time",
        topic="Graphs",
        difficulty="Medium",
        statement=(
            "times[i] = [u, v, w] is a directed edge from u to v taking w time; nodes are "
            "1..n. A signal starts at node k. Return how long until every node has received "
            "it, or -1 if some node is unreachable."
        ),
        function="network_delay_time",
        starter="def network_delay_time(times, n, k):\n    pass",
        hints=[
            "Shortest paths from one source with non-negative weights: Dijkstra.",
            "The answer is the largest of the shortest distances.",
        ],
        solution="""
import heapq


def network_delay_time(times, n, k):
    graph = {}
    for u, v, w in times:
        graph.setdefault(u, []).append((v, w))
    dist = {}
    heap = [(0, k)]
    while heap:
        d, node = heapq.heappop(heap)
        if node in dist:
            continue
        dist[node] = d
        for nxt, w in graph.get(node, []):
            if nxt not in dist:
                heapq.heappush(heap, (d + w, nxt))
    return max(dist.values()) if len(dist) == n else -1
""",
        complexity="O(E log V) time, O(V + E) space.",
        tests=[
            ([[[2, 1, 1], [2, 3, 1], [3, 4, 1]], 4, 2], 2),
            ([[[1, 2, 1]], 2, 1], 1),
            ([[[1, 2, 1]], 2, 2], -1),
            ([[[1, 2, 5], [1, 3, 1], [3, 2, 1]], 3, 1], 2),
            ([[], 1, 1], 0),
        ],
    ),
    _p(
        id="number-of-connected-components",
        title="Number of Connected Components",
        topic="Graphs",
        difficulty="Medium",
        statement=("Given n nodes 0..n-1 and a list of undirected edges, return the number of connected components."),
        function="count_components",
        starter="def count_components(n, edges):\n    pass",
        hints=[
            "Union-find: start with n components and subtract one per successful union.",
            "Path compression keeps find() nearly constant time.",
        ],
        solution="""
def count_components(n, edges):
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    count = n
    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
            count -= 1
    return count
""",
        complexity="O((V + E) * alpha(V)) time, O(V) space.",
        tests=[
            ([5, [[0, 1], [1, 2], [3, 4]]], 2),
            ([5, [[0, 1], [1, 2], [2, 3], [3, 4]]], 1),
            ([3, []], 3),
            ([4, [[0, 1], [1, 0], [2, 3], [0, 1]]], 2),
            ([0, []], 0),
        ],
    ),
    # -------------------------------------------------------------- Heaps
    _p(
        id="kth-largest-element",
        title="Kth Largest Element in an Array",
        topic="Heaps",
        difficulty="Medium",
        statement="Return the k-th largest value in nums (k = 1 is the maximum). Duplicates count.",
        function="find_kth_largest",
        starter="def find_kth_largest(nums, k):\n    pass",
        hints=[
            "Keep a min-heap holding the k largest values seen so far.",
            "Its root is the answer once every number has been offered.",
        ],
        solution="""
import heapq


def find_kth_largest(nums, k):
    heap = []
    for x in nums:
        if len(heap) < k:
            heapq.heappush(heap, x)
        elif x > heap[0]:
            heapq.heapreplace(heap, x)
    return heap[0]
""",
        complexity="O(n log k) time, O(k) space.",
        tests=[
            ([[3, 2, 1, 5, 6, 4], 2], 5),
            ([[3, 2, 3, 1, 2, 4, 5, 5, 6], 4], 4),
            ([[1], 1], 1),
            ([[-1, -2, -3], 3], -3),
        ],
    ),
    _p(
        id="merge-k-sorted-lists",
        title="Merge K Sorted Lists",
        topic="Heaps",
        difficulty="Hard",
        statement=(
            "Given a list of sorted Python lists, merge them into one sorted list. "
            "Aim for O(N log k) where N is the total number of values."
        ),
        function="merge_k_sorted",
        starter="def merge_k_sorted(lists):\n    pass",
        hints=[
            "Only the current head of each list can be the next smallest value.",
            "Keep (value, list index, position) in a heap of size at most k.",
        ],
        solution="""
import heapq


def merge_k_sorted(lists):
    heap = [(lst[0], i, 0) for i, lst in enumerate(lists) if lst]
    heapq.heapify(heap)
    out = []
    while heap:
        value, i, pos = heapq.heappop(heap)
        out.append(value)
        if pos + 1 < len(lists[i]):
            heapq.heappush(heap, (lists[i][pos + 1], i, pos + 1))
    return out
""",
        complexity="O(N log k) time, O(k) extra space.",
        tests=[
            ([[[1, 4, 5], [1, 3, 4], [2, 6]]], [1, 1, 2, 3, 4, 4, 5, 6]),
            ([[]], []),
            ([[[]]], []),
            ([[[1], [], [0, 2]]], [0, 1, 2]),
        ],
    ),
    _p(
        id="k-closest-points-to-origin",
        title="K Closest Points to Origin",
        topic="Heaps",
        difficulty="Medium",
        statement=(
            "Return the k points [x, y] closest to the origin by Euclidean distance, "
            "in any order. The answer is unique."
        ),
        function="k_closest",
        starter="def k_closest(points, k):\n    pass",
        hints=[
            "Compare squared distances; no square root needed.",
            "A max-heap of size k (negate the distance) discards the farthest point each time.",
        ],
        solution="""
import heapq


def k_closest(points, k):
    heap = []
    for x, y in points:
        item = (-(x * x + y * y), x, y)
        if len(heap) < k:
            heapq.heappush(heap, item)
        elif item > heap[0]:
            heapq.heapreplace(heap, item)
    return [[x, y] for _, x, y in heap]
""",
        complexity="O(n log k) time, O(k) space.",
        compare="unordered",
        tests=[
            ([[[1, 3], [-2, 2]], 1], [[-2, 2]]),
            ([[[3, 3], [5, -1], [-2, 4]], 2], [[3, 3], [-2, 4]]),
            ([[[0, 1]], 1], [[0, 1]]),
            ([[[2, 2], [1, 1], [3, 3], [0, 0]], 3], [[0, 0], [1, 1], [2, 2]]),
        ],
    ),
    # ------------------------------------------------ Dynamic Programming
    _p(
        id="climbing-stairs",
        title="Climbing Stairs",
        topic="Dynamic Programming",
        difficulty="Easy",
        statement="You climb 1 or 2 steps at a time. How many distinct ways reach step n?",
        function="climb_stairs",
        starter="def climb_stairs(n):\n    pass",
        hints=[
            "The last move was either 1 step or 2 steps.",
            "ways(n) = ways(n - 1) + ways(n - 2); you only need the last two values.",
        ],
        solution="""
def climb_stairs(n):
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a
""",
        complexity="O(n) time, O(1) space.",
        tests=[([1], 1), ([2], 2), ([3], 3), ([5], 8), ([30], 1346269), ([0], 1)],
    ),
    _p(
        id="house-robber",
        title="House Robber",
        topic="Dynamic Programming",
        difficulty="Medium",
        statement=("nums[i] is the cash in house i. You cannot rob two adjacent houses. Return the most you can rob."),
        function="rob",
        starter="def rob(nums):\n    pass",
        hints=[
            "At each house choose: skip it, or rob it plus the best up to two houses back.",
            "best[i] = max(best[i - 1], best[i - 2] + nums[i]).",
        ],
        solution="""
def rob(nums):
    skip, take = 0, 0
    for x in nums:
        skip, take = take, max(take, skip + x)
    return take
""",
        complexity="O(n) time, O(1) space.",
        tests=[
            ([[1, 2, 3, 1]], 4),
            ([[2, 7, 9, 3, 1]], 12),
            ([[]], 0),
            ([[5]], 5),
            ([[2, 1, 1, 2]], 4),
        ],
    ),
    _p(
        id="coin-change",
        title="Coin Change",
        topic="Dynamic Programming",
        difficulty="Medium",
        statement=(
            "Return the fewest coins needed to make amount using unlimited coins of the "
            "given denominations, or -1 if it cannot be made."
        ),
        function="coin_change",
        starter="def coin_change(coins, amount):\n    pass",
        hints=[
            "Greedy fails (coins [1, 3, 4], amount 6).",
            "dp[a] = 1 + min(dp[a - c]) over every coin c <= a.",
        ],
        solution="""
def coin_change(coins, amount):
    inf = amount + 1
    dp = [0] + [inf] * amount
    for a in range(1, amount + 1):
        for c in coins:
            if c <= a and dp[a - c] + 1 < dp[a]:
                dp[a] = dp[a - c] + 1
    return dp[amount] if dp[amount] < inf else -1
""",
        complexity="O(amount * len(coins)) time, O(amount) space.",
        tests=[
            ([[1, 2, 5], 11], 3),
            ([[2], 3], -1),
            ([[1], 0], 0),
            ([[1, 3, 4], 6], 2),
            ([[186, 419, 83, 408], 6249], 20),
        ],
    ),
    _p(
        id="longest-increasing-subsequence",
        title="Longest Increasing Subsequence",
        topic="Dynamic Programming",
        difficulty="Medium",
        statement="Return the length of the longest strictly increasing subsequence of nums.",
        function="length_of_lis",
        starter="def length_of_lis(nums):\n    pass",
        hints=[
            "O(n^2): dp[i] = longest subsequence ending at i.",
            "O(n log n): keep the smallest possible tail for each length and binary search it.",
        ],
        solution="""
from bisect import bisect_left


def length_of_lis(nums):
    tails = []
    for x in nums:
        i = bisect_left(tails, x)
        if i == len(tails):
            tails.append(x)
        else:
            tails[i] = x
    return len(tails)
""",
        complexity="O(n log n) time, O(n) space (patience sorting).",
        tests=[
            ([[10, 9, 2, 5, 3, 7, 101, 18]], 4),
            ([[0, 1, 0, 3, 2, 3]], 4),
            ([[7, 7, 7, 7]], 1),
            ([[]], 0),
            ([[1, 2, 3, 4, 5]], 5),
        ],
    ),
    _p(
        id="longest-common-subsequence",
        title="Longest Common Subsequence",
        topic="Dynamic Programming",
        difficulty="Medium",
        statement="Return the length of the longest subsequence common to strings a and b.",
        function="longest_common_subsequence",
        starter="def longest_common_subsequence(a, b):\n    pass",
        hints=[
            "Compare the last characters of the two prefixes.",
            "Equal: 1 + dp[i-1][j-1]. Otherwise: max(dp[i-1][j], dp[i][j-1]).",
        ],
        solution="""
def longest_common_subsequence(a, b):
    prev = [0] * (len(b) + 1)
    for ch in a:
        cur = [0]
        for j, other in enumerate(b, 1):
            cur.append(prev[j - 1] + 1 if ch == other else max(prev[j], cur[j - 1]))
        prev = cur
    return prev[-1]
""",
        complexity="O(n * m) time, O(m) space with a rolling row.",
        tests=[
            (["abcde", "ace"], 3),
            (["abc", "abc"], 3),
            (["abc", "def"], 0),
            (["", "abc"], 0),
            (["bsbininm", "jmjkbkjkv"], 1),
        ],
    ),
    _p(
        id="edit-distance",
        title="Edit Distance",
        topic="Dynamic Programming",
        difficulty="Hard",
        statement=(
            "Return the minimum number of single-character inserts, deletes and "
            "replacements needed to turn string a into string b."
        ),
        function="min_distance",
        starter="def min_distance(a, b):\n    pass",
        hints=[
            "dp[i][j] = cost to convert the first i characters of a into the first j of b.",
            "If the characters match take dp[i-1][j-1]; otherwise 1 + min(insert, delete, replace).",
        ],
        solution="""
def min_distance(a, b):
    prev = list(range(len(b) + 1))
    for i, ch in enumerate(a, 1):
        cur = [i]
        for j, other in enumerate(b, 1):
            if ch == other:
                cur.append(prev[j - 1])
            else:
                cur.append(1 + min(prev[j], cur[j - 1], prev[j - 1]))
        prev = cur
    return prev[-1]
""",
        complexity="O(n * m) time, O(m) space.",
        tests=[
            (["horse", "ros"], 3),
            (["intention", "execution"], 5),
            (["", "abc"], 3),
            (["abc", ""], 3),
            (["same", "same"], 0),
        ],
    ),
    # ------------------------------------------------------- Backtracking
    _p(
        id="subsets",
        title="Subsets",
        topic="Backtracking",
        difficulty="Medium",
        statement="Return every subset of the distinct integers in nums, in any order.",
        function="subsets",
        starter="def subsets(nums):\n    pass",
        hints=[
            "Each element is either in or out: 2^n subsets.",
            "Recurse on an index, branching on include / exclude.",
        ],
        solution="""
def subsets(nums):
    out = []

    def walk(i, chosen):
        if i == len(nums):
            out.append(chosen[:])
            return
        walk(i + 1, chosen)
        chosen.append(nums[i])
        walk(i + 1, chosen)
        chosen.pop()

    walk(0, [])
    return out
""",
        complexity="O(n * 2^n) time and output space.",
        compare="unordered_nested",
        tests=[
            ([[1, 2, 3]], [[], [1], [2], [3], [1, 2], [1, 3], [2, 3], [1, 2, 3]]),
            ([[0]], [[], [0]]),
            ([[]], [[]]),
        ],
    ),
    _p(
        id="permutations",
        title="Permutations",
        topic="Backtracking",
        difficulty="Medium",
        statement="Return every ordering of the distinct integers in nums. The list order is free.",
        function="permute",
        starter="def permute(nums):\n    pass",
        hints=[
            "Build the permutation one position at a time.",
            "Track which values are already used and undo the choice after recursing.",
        ],
        solution="""
def permute(nums):
    out = []

    def walk(current, remaining):
        if not remaining:
            out.append(current)
            return
        for i, x in enumerate(remaining):
            walk(current + [x], remaining[:i] + remaining[i + 1 :])

    walk([], nums)
    return out
""",
        complexity="O(n * n!) time and output space.",
        compare="unordered",
        tests=[
            (
                [[1, 2, 3]],
                [[1, 2, 3], [1, 3, 2], [2, 1, 3], [2, 3, 1], [3, 1, 2], [3, 2, 1]],
            ),
            ([[0, 1]], [[0, 1], [1, 0]]),
            ([[1]], [[1]]),
        ],
    ),
    _p(
        id="combination-sum",
        title="Combination Sum",
        topic="Backtracking",
        difficulty="Medium",
        statement=(
            "Return all unique combinations of candidates (distinct positive integers, "
            "each usable any number of times) that sum to target. Any order."
        ),
        function="combination_sum",
        starter="def combination_sum(candidates, target):\n    pass",
        hints=[
            "Avoid duplicates by only using candidates from the current index onward.",
            "Sort first so you can stop as soon as a candidate exceeds what is left.",
        ],
        solution="""
def combination_sum(candidates, target):
    candidates = sorted(candidates)
    out = []

    def walk(start, remaining, chosen):
        if remaining == 0:
            out.append(chosen[:])
            return
        for i in range(start, len(candidates)):
            if candidates[i] > remaining:
                break
            chosen.append(candidates[i])
            walk(i, remaining - candidates[i], chosen)
            chosen.pop()

    walk(0, target, [])
    return out
""",
        complexity="Exponential in target / min(candidates); pruning keeps it practical.",
        compare="unordered_nested",
        tests=[
            ([[2, 3, 6, 7], 7], [[2, 2, 3], [7]]),
            ([[2, 3, 5], 8], [[2, 2, 2, 2], [2, 3, 3], [3, 5]]),
            ([[2], 1], []),
            ([[1], 2], [[1, 1]]),
        ],
    ),
    _p(
        id="generate-parentheses",
        title="Generate Parentheses",
        topic="Backtracking",
        difficulty="Medium",
        statement="Return every well-formed string made of n pairs of parentheses, in any order.",
        function="generate_parenthesis",
        starter="def generate_parenthesis(n):\n    pass",
        hints=[
            "You may add '(' while fewer than n are open.",
            "You may add ')' only while it would not exceed the number of '(' so far.",
        ],
        solution="""
def generate_parenthesis(n):
    out = []

    def walk(current, opened, closed):
        if len(current) == 2 * n:
            out.append(current)
            return
        if opened < n:
            walk(current + "(", opened + 1, closed)
        if closed < opened:
            walk(current + ")", opened, closed + 1)

    walk("", 0, 0)
    return out
""",
        complexity="O(4^n / sqrt(n)) results (the n-th Catalan number), each of length 2n.",
        compare="unordered",
        tests=[
            ([3], ["((()))", "(()())", "(())()", "()(())", "()()()"]),
            ([1], ["()"]),
            ([2], ["(())", "()()"]),
            ([0], [""]),
        ],
    ),
]

_BY_ID = {p.id: p for p in PROBLEMS}


def get_problem(problem_id: str) -> Problem | None:
    return _BY_ID.get(problem_id)


def list_problems(topic: str | None = None, difficulty: str | None = None) -> list[Problem]:
    return [p for p in PROBLEMS if (not topic or p.topic == topic) and (not difficulty or p.difficulty == difficulty)]
