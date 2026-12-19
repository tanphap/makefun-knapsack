import os
from bisect import bisect_right
from collections import Counter
from functools import cmp_to_key
from math import gcd

PARETO_CAP = 12000
PARETO_BUDGET = 250000
NODE_BUDGET = 20000
BITSET_LIMIT = 2000000


def group_items(items, capacity):
    counts = Counter()
    bonus = 0
    for weight, value in items:
        if value <= 0 or weight > capacity:
            continue
        if weight == 0:
            bonus += value
        else:
            counts[weight, value] += 1

    grouped = []
    for (weight, value), count in counts.items():
        chunk = 1
        while count:
            take = min(chunk, count)
            pseudo_weight = take * weight
            if pseudo_weight <= capacity:
                grouped.append((pseudo_weight, take * value))
            count -= take
            chunk <<= 1
    return grouped, bonus


def subset_sums(weights, capacity):
    sums = [0]
    for weight in weights:
        limit = capacity - weight
        sums += [total + weight for total in sums if total <= limit]
    return sums


def subset_mitm(weights, capacity):
    middle = len(weights) // 2
    a_sums = subset_sums(weights[:middle], capacity)
    b_sums = subset_sums(weights[middle:], capacity)
    b_sums.sort()

    br = bisect_right
    return max([a + b_sums[br(b_sums, capacity - a) - 1] for a in a_sums])


def equal_density_value(items, capacity):
    divisor = 0
    for weight, _ in items:
        divisor = gcd(divisor, weight)

    weights = [weight // divisor for weight, _ in items]
    limit = capacity // divisor
    total = sum(weights)

    if total <= limit:
        packed = total
    elif limit <= BITSET_LIMIT:
        reachable = 1
        mask = (1 << (limit + 1)) - 1
        for weight in weights:
            reachable = (reachable | (reachable << weight)) & mask
        packed = reachable.bit_length() - 1
    else:
        packed = subset_mitm(weights, limit)

    weight, value = items[0]
    return packed * divisor * value // weight


def enumerate_half(items, capacity):
    states = [(0, 0)]
    for weight, value in items:
        limit = capacity - weight
        states += [
            (old_weight + weight, old_value + value)
            for old_weight, old_value in states
            if old_weight <= limit
        ]
    return states


def general_mitm(items, capacity):
    middle = len(items) // 2
    left = enumerate_half(items[:middle], capacity)
    right = enumerate_half(items[middle:], capacity)
    right.sort()

    weights = []
    values = []
    best = -1
    for weight, value in right:
        if value > best:
            if weights and weights[-1] == weight:
                values[-1] = value
            else:
                weights.append(weight)
                values.append(value)
            best = value
    del right

    br = bisect_right
    return max(
        value + values[br(weights, capacity - weight) - 1]
        for weight, value in left
    )


def density_compare(a, b):
    difference = a[1] * b[0] - b[1] * a[0]
    if difference:
        return -1 if difference > 0 else 1
    if a[0] != b[0]:
        return -1 if a[0] > b[0] else 1
    return 0


def branch_and_bound(items, capacity):
    n = len(items)
    weights = [item[0] for item in items]
    values = [item[1] for item in items]
    prefix_weights = [0]
    prefix_values = [0]

    for weight, value in items:
        prefix_weights.append(prefix_weights[-1] + weight)
        prefix_values.append(prefix_values[-1] + value)

    remaining = capacity
    best = 0
    for weight, value in items:
        if weight <= remaining:
            remaining -= weight
            best += value
    best = max(best, max(values))

    total_weight = prefix_weights[-1]
    total_value = prefix_values[-1]
    stack = [(0, capacity, 0)]
    br = bisect_right
    nodes = 0

    while stack:
        if nodes >= NODE_BUDGET:
            return best, False
        index, remaining, profit = stack.pop()
        nodes += 1

        if profit > best:
            best = profit
        if index == n:
            continue

        if total_weight - prefix_weights[index] <= remaining:
            candidate = profit + total_value - prefix_values[index]
            if candidate > best:
                best = candidate
            continue

        target = prefix_weights[index] + remaining
        end = br(prefix_weights, target, index + 1) - 1
        bound = profit + prefix_values[end] - prefix_values[index]
        if end < n:
            bound += (
                (target - prefix_weights[end]) * values[end] // weights[end]
            )
        if bound <= best:
            continue

        weight = weights[index]
        next_index = index + 1
        stack.append((next_index, remaining, profit))
        if weight <= remaining:
            stack.append(
                (next_index, remaining - weight, profit + values[index])
            )

    return best, True


def pareto_dp(items, capacity, incumbent):
    states = [(0, 0)]
    inspected = 0

    for weight, value in items:
        left_size = len(states)
        if left_size > PARETO_CAP:
            return None

        shifted = []
        limit = capacity - weight
        for old_weight, old_value in states:
            if old_weight > limit:
                break
            shifted.append((old_weight + weight, old_value + value))

        right_size = len(shifted)
        # Charge all candidates before merging, including equal-weight pairs.
        inspected += left_size + right_size
        if inspected > PARETO_BUDGET:
            return None

        merged = []
        append = merged.append
        left_index = 0
        right_index = 0
        highest_value = -1

        while left_index < left_size and right_index < right_size:
            left_weight, left_value = states[left_index]
            right_weight, right_value = shifted[right_index]

            if left_weight < right_weight:
                next_weight = left_weight
                next_value = left_value
                left_index += 1
            elif right_weight < left_weight:
                next_weight = right_weight
                next_value = right_value
                right_index += 1
            else:
                next_weight = left_weight
                next_value = max(left_value, right_value)
                left_index += 1
                right_index += 1

            if next_value > highest_value:
                append((next_weight, next_value))
                highest_value = next_value
                if len(merged) > PARETO_CAP:
                    return None

        while left_index < left_size:
            next_weight, next_value = states[left_index]
            left_index += 1
            if next_value > highest_value:
                append((next_weight, next_value))
                highest_value = next_value
                if len(merged) > PARETO_CAP:
                    return None

        while right_index < right_size:
            next_weight, next_value = shifted[right_index]
            right_index += 1
            if next_value > highest_value:
                append((next_weight, next_value))
                highest_value = next_value
                if len(merged) > PARETO_CAP:
                    return None

        states = merged

    return max(incumbent, states[-1][1])


def solve_knapsack(items, capacity):
    items, bonus = group_items(items, capacity)
    if not items:
        return bonus

    if sum(weight for weight, _ in items) <= capacity:
        return bonus + sum(value for _, value in items)

    first_weight, first_value = items[0]
    if all(
        value * first_weight == first_value * weight
        for weight, value in items
    ):
        return bonus + equal_density_value(items, capacity)

    # Small instances avoid both search-budget and frontier-growth overhead.
    if len(items) <= 24:
        return bonus + general_mitm(items, capacity)

    items.sort(key=cmp_to_key(density_compare))
    incumbent, complete = branch_and_bound(items, capacity)
    if complete:
        return bonus + incumbent

    answer = pareto_dp(items, capacity, incumbent)
    if answer is None:
        answer = general_mitm(items, capacity)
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
