// One-shot runner linking the official, unmodified Tiger algorithm.
#include <chrono>
#include <iostream>
#include <stdexcept>
#include <string>
#include "egraphin.h"
#include "greedy.h"
#include "main.h"
#include "tiger.h"

Config g_config;

int main(int argc, const char** argv) {
    if (argc != 3) return 2;
    EClassId root;
    if (scanf("%d", &root) != 1) return 3;
    const auto graph = read_egraph(stdin);
    const auto costs = compute_statewalk_cost(graph);
    const auto start = std::chrono::steady_clock::now();
    const auto result = extract_regionalized_egraph_tiger(
        graph, root, costs, std::string(argv[1]) == "1", std::string(argv[2]) == "1");
    const auto elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now() - start);
    std::cout.precision(12);
    std::cout << "SECONDS " << elapsed.count() << '\n';
    for (const auto& node : result) {
        std::cout << "NODE " << node.c << ' ' << node.n;
        for (auto child : node.ch) std::cout << ' ' << child;
        std::cout << '\n';
    }
}

