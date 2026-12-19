# Plan — Exact 0/1 Knapsack (make.fun, fastest wins)

Gate: Superpowers §11 LIGHT — plan này → coder cx/gpt-6-astra → critic diff review (≤2 vòng) → verify thật (grade-local + benchmark) → commit. Không nộp, không trả fee (Pháp quyết).

## Bài toán
- main.py (Python 3.13, stdlib only, chạy `python3 -P -s main.py`).
- Đọc file duy nhất trong thư mục input (env MAKEFUN_INPUT_DIR, fallback /input), ghi /output/<id>.out (env MAKEFUN_OUTPUT_DIR, fallback /output). Tên file ra = tên file vào đổi đuôi .out.
- Input: T (1..64); mỗi instance: "N W" (N 1..36, W ≤ 1e12), N dòng "w v" (1..1e12). Output: T dòng, mỗi dòng max value chính xác.
- Chấm: qua hết hidden tests, thắng bằng ít CPU nhất. Cap 2s/test (2.5s weakly-correlated N=36, 3s edge). Tối ưu tốc độ nhưng KHÔNG được sai.

## Thiết kế solver (hybrid, exact mọi trường hợp)
1. Tiền xử lý: bỏ item w>W; nếu tổng w ≤ W → đáp án tổng v. N nhỏ (≤22): meet-in-the-middle trực tiếp.
2. Meet-in-the-middle + Pareto pruning là xương sống cho N≤36: chia đôi, liệt kê subsets mỗi nửa (≤2^18), cắt Pareto (w tăng, v tăng nghiêm ngặt), ghép bằng binary search. Worst-case bị chặn cứng, không phụ thuộc tương quan.
3. Branch-and-bound (density order, fractional bound, greedy incumbent) chạy trước cho instance dễ — thường kết thúc rất nhanh; nếu B&B vượt ngưỡng node thì chuyển MITM (kết quả exact như nhau).
4. Trường hợp đặc biệt nhanh: subset-sum (v=w), identical items, profit-ceiling có thể hưởng lợi từ Pareto tự nhiên.
5. I/O: đọc bytes, parse bằng map(int, data.split()) — nhanh nhất stdlib. Không import nặng.

## Kiểm chứng
- grade-local trên 4 examples của kit: 0 fail.
- Benchmark tự sinh: strongly/weakly/almost correlated, subset-sum, profit-ceiling, identical, N=36, W~1e12, T=64; đối chiếu đáp án với solver tham chiếu độc lập (DP Pareto chậm) trên instance nhỏ-trung.
- Đo thời gian worst-case mỗi họ; mục tiêu <0.5s/test trên máy này.
