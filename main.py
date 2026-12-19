"""Exact 0/1 knapsack solver for batches of up to 64 instances.

Strategy, all in exact integer arithmetic (no floats anywhere):

1. Normalise: drop useless items, collect zero-weight value as a bonus,
   and compress identical items with binary splitting.
2. Equal-density instances (value proportional to weight) reduce to a
   subset-sum problem, solved by bitset DP when the scaled capacity is
   small and by meet-in-the-middle otherwise.
3. Small instances go straight to meet-in-the-middle.
4. Larger ones run a density-ordered branch-and-bound with an exact
   integer LP bound under a node budget; families where that bound is
   weak fall through to an incremental Pareto-frontier DP under state
   and work budgets, with meet-in-the-middle as the final fallback.
"""

import os
from bisect import bisect_right
from collections import Counter
from functools import cmp_to_key
from math import gcd

FRONTIER_CAP = 12000
FRONTIER_WORK_BUDGET = 250000
SEARCH_NODE_BUDGET = 20000
BITSET_CAPACITY_LIMIT = 2000000
DIRECT_MITM_MAX_ITEMS = 24


def compress_items(items, capacity):
    """Filter dead items and binary-split duplicates.

    Returns (pseudo_items, bonus): pseudo_items are (weight, value)
    pairs that fit the capacity; bonus is value from zero-weight items.
    """
    counts = Counter()
    bonus = 0
    for weight, value in items:
        if value <= 0 or weight > capacity:
            continue
        if weight == 0:
            bonus += value
        else:
            counts[weight, value] += 1

    pseudo = []
    for (weight, value), count in counts.items():
        chunk = 1
        while count:
            take = min(chunk, count)
            if take * weight <= capacity:
                pseudo.append((take * weight, take * value))
            count -= take
            chunk <<= 1
    return pseudo, bonus


def subset_sums(weights, capacity):
    """Every achievable subset total not exceeding capacity."""
    sums = [0]
    for weight in weights:
        ceiling = capacity - weight
        sums += [total + weight for total in sums if total <= ceiling]
    return sums


def subset_mitm(weights, capacity):
    """Largest subset total <= capacity, via meet-in-the-middle."""
    middle = len(weights) // 2
    left_sums = subset_sums(weights[:middle], capacity)
    right_sums = sorted(subset_sums(weights[middle:], capacity))
    br = bisect_right
    return max(a + right_sums[br(right_sums, capacity - a) - 1]
               for a in left_sums)


def equal_density_answer(items, capacity):
    """Answer when every item has the same value/weight ratio."""
    divisor = 0
    for weight, _ in items:
        divisor = gcd(divisor, weight)

    scaled = [weight // divisor for weight, _ in items]
    limit = capacity // divisor
    total = sum(scaled)

    if total <= limit:
        packed = total
    elif limit <= BITSET_CAPACITY_LIMIT:
        reachable = 1
        mask = (1 << (limit + 1)) - 1
        for weight in scaled:
            reachable = (reachable | (reachable << weight)) & mask
        packed = reachable.bit_length() - 1
    else:
        packed = subset_mitm(scaled, limit)

    first_weight, first_value = items[0]
    return packed * divisor * first_value // first_weight


def enumerate_half(items, capacity):
    """All (weight, value) subset states of one half within capacity."""
    states = [(0, 0)]
    for weight, value in items:
        ceiling = capacity - weight
        states += [(w + weight, v + value) for w, v in states
                   if w <= ceiling]
    return states


def mitm_answer(items, capacity):
    """Exact optimum by meet-in-the-middle over Pareto-pruned halves."""
    middle = len(items) // 2
    left = enumerate_half(items[:middle], capacity)
    right = enumerate_half(items[middle:], capacity)
    right.sort()

    frontier_weights = []
    frontier_values = []
    best_seen = -1
    for weight, value in right:
        if value > best_seen:
            if frontier_weights and frontier_weights[-1] == weight:
                frontier_values[-1] = value
            else:
                frontier_weights.append(weight)
                frontier_values.append(value)
            best_seen = value
    del right

    # Prune dominated left states too: sorted by weight, keep only
    # states whose value exceeds every lighter state's value. A pruned
    # state can never beat the lighter, richer state that dominates it,
    # so the final scan shrinks without changing the optimum.
    left.sort()
    pruned_left = []
    best_seen = -1
    for weight, value in left:
        if value > best_seen:
            if pruned_left and pruned_left[-1][0] == weight:
                pruned_left[-1] = (weight, value)
            else:
                pruned_left.append((weight, value))
            best_seen = value
    del left

    br = bisect_right
    return max(
        value + frontier_values[br(frontier_weights, capacity - weight) - 1]
        for weight, value in pruned_left
    )


def density_order(a, b):
    """Comparator: higher density first, ties broken by larger weight."""
    cross = a[1] * b[0] - b[1] * a[0]
    if cross:
        return -1 if cross > 0 else 1
    if a[0] != b[0]:
        return -1 if a[0] > b[0] else 1
    return 0


def branch_and_bound(items, capacity):
    """Density-ordered DFS with an exact integer LP bound.

    Returns (best_value, complete). complete is False when the node
    budget ran out, in which case best_value is a valid incumbent.
    """
    n = len(items)
    weights = [item[0] for item in items]
    values = [item[1] for item in items]
    prefix_w = [0]
    prefix_v = [0]
    for weight, value in items:
        prefix_w.append(prefix_w[-1] + weight)
        prefix_v.append(prefix_v[-1] + value)

    # Greedy incumbent in density order, floored by the best single item.
    room = capacity
    best = 0
    for weight, value in items:
        if weight <= room:
            room -= weight
            best += value
    best = max(best, max(values))

    total_w = prefix_w[-1]
    total_v = prefix_v[-1]
    br = bisect_right
    stack = [(0, capacity, 0)]
    nodes = 0

    while stack:
        if nodes >= SEARCH_NODE_BUDGET:
            return best, False
        index, room, profit = stack.pop()
        nodes += 1

        if profit > best:
            best = profit
        if index == n:
            continue

        if total_w - prefix_w[index] <= room:
            candidate = profit + total_v - prefix_v[index]
            if candidate > best:
                best = candidate
            continue

        target = prefix_w[index] + room
        end = br(prefix_w, target, index + 1) - 1
        bound = profit + prefix_v[end] - prefix_v[index]
        if end < n:
            bound += (target - prefix_w[end]) * values[end] // weights[end]
        if bound <= best:
            continue

        nxt = index + 1
        stack.append((nxt, room, profit))
        if weights[index] <= room:
            stack.append((nxt, room - weights[index],
                          profit + values[index]))

    return best, True


def pareto_dp(items, capacity, incumbent):
    """Incremental Pareto-frontier DP.

    Returns the optimum, or None when the frontier cap or the work
    budget is exceeded (the caller then falls back to MITM).
    """
    states = [(0, 0)]
    inspected = 0

    for weight, value in items:
        left_size = len(states)
        if left_size > FRONTIER_CAP:
            return None

        ceiling = capacity - weight
        shifted = []
        for old_w, old_v in states:
            if old_w > ceiling:
                break
            shifted.append((old_w + weight, old_v + value))

        # Charge every candidate before merging, equal-weight pairs too.
        inspected += left_size + len(shifted)
        if inspected > FRONTIER_WORK_BUDGET:
            return None

        merged = []
        append = merged.append
        li = 0
        ri = 0
        right_size = len(shifted)
        highest = -1

        while li < left_size and ri < right_size:
            lw, lv = states[li]
            rw, rv = shifted[ri]
            if lw < rw:
                next_w, next_v = lw, lv
                li += 1
            elif rw < lw:
                next_w, next_v = rw, rv
                ri += 1
            else:
                next_w, next_v = lw, max(lv, rv)
                li += 1
                ri += 1
            if next_v > highest:
                append((next_w, next_v))
                highest = next_v
                if len(merged) > FRONTIER_CAP:
                    return None

        while li < left_size:
            next_w, next_v = states[li]
            li += 1
            if next_v > highest:
                append((next_w, next_v))
                highest = next_v
                if len(merged) > FRONTIER_CAP:
                    return None

        while ri < right_size:
            next_w, next_v = shifted[ri]
            ri += 1
            if next_v > highest:
                append((next_w, next_v))
                highest = next_v
                if len(merged) > FRONTIER_CAP:
                    return None

        states = merged

    return max(incumbent, states[-1][1])


def solve_knapsack(items, capacity):
    items, bonus = compress_items(items, capacity)
    if not items:
        return bonus

    if sum(w for w, _ in items) <= capacity:
        return bonus + sum(v for _, v in items)

    first_w, first_v = items[0]
    if all(v * first_w == first_v * w for w, v in items):
        return bonus + equal_density_answer(items, capacity)

    # Small instances skip both the search budget and frontier growth.
    if len(items) <= DIRECT_MITM_MAX_ITEMS:
        return bonus + mitm_answer(items, capacity)

    items.sort(key=cmp_to_key(density_order))
    incumbent, complete = branch_and_bound(items, capacity)
    if complete:
        return bonus + incumbent

    answer = pareto_dp(items, capacity, incumbent)
    if answer is None:
        answer = mitm_answer(items, capacity)
    return bonus + answer


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")

    with os.scandir(input_dir) as entries:
        input_files = [entry.path for entry in entries if entry.is_file()]
    if len(input_files) != 1:
        raise ValueError("Expected exactly one input file")

    input_path = input_files[0]
    with open(input_path, "rb") as source:
        tokens = iter(map(int, source.read().split()))

    test_count = next(tokens)
    answers = []
    for _ in range(test_count):
        count = next(tokens)
        capacity = next(tokens)
        items = [(next(tokens), next(tokens)) for _ in range(count)]
        answers.append(str(solve_knapsack(items, capacity)))

    os.makedirs(output_dir, exist_ok=True)
    basename = os.path.splitext(os.path.basename(input_path))[0] + ".out"
    output_path = os.path.join(output_dir, basename)
    with open(output_path, "w", encoding="ascii") as destination:
        destination.write("\n".join(answers))
        if answers:
            destination.write("\n")


if __name__ == "__main__":
    main()
