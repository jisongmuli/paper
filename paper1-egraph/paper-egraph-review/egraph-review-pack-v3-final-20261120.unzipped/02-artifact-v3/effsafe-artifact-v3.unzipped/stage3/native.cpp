#include <algorithm>
#include <chrono>
#include <iostream>
#include <set>
#include <string>
#include "egraphin.h"
#include "greedy.h"
#include "json2egraphin.h"
#include "main.h"
#include "regionalize.h"
#include "statewalkdp.h"
#include "tiger.h"

Config g_config;

static void write_hex(const std::string& s) {
    constexpr char digit[] = "0123456789abcdef";
    for (unsigned char c : s) std::cout << digit[c >> 4] << digit[c & 15];
}

static void readout(const EGraph& graph, const std::vector<EClassId>& wrappers) {
    std::set<EClassId> seen;
    for (auto c : wrappers) {
        std::set<EClassId> bodies;
        for (const auto& node : graph.eclasses[c].enodes)
            if (node.get_op() == "Function" && node.ch.size() == 4) bodies.insert(node.ch.back());
        if (bodies.empty()) std::cout << "WRAPPER_WITHOUT_BODY " << c << '\n';
        for (auto body : bodies)
            if (seen.insert(body).second) std::cout << "ROOT " << body << '\n';
    }
    for (EClassId c = 0; c < static_cast<EClassId>(graph.neclasses()); ++c) {
        const auto& cls = graph.eclasses[c];
        std::cout << "CLASS " << c << ' ' << cls.isEffectful << '\n';
        for (ENodeId n = 0; n < static_cast<ENodeId>(cls.nenodes()); ++n) {
            const auto& node = cls.enodes[n];
            std::cout << "CAND " << c << ' ' << n << ' ' << get_enode_cost(node) << ' ';
            write_hex(node.get_op());
            for (auto child : node.ch) std::cout << ' ' << child;
            std::cout << '\n';
        }
    }
}

static int run_tiger(const EGraph& graph, EClassId body) {
    if (body < 0 || body >= static_cast<EClassId>(graph.neclasses())) return 3;
    const auto [region, root_and_map] = construct_regionalized_egraph(graph, body);
    const auto& [root, map] = root_and_map;
    const auto costs = project_statewalk_cost(map, compute_statewalk_cost(graph));
    const auto start = std::chrono::steady_clock::now();
    const auto extraction = extract_regionalized_egraph_tiger(region, root, costs, true, true);
    const auto elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now() - start);
    std::cout.precision(15);
    std::cout << "SECONDS " << elapsed.count() << '\n';
    if (extraction.empty()) return 4;
    const auto result = project_extraction(map, extraction);
    for (const auto& n : result) {
        std::cout << "TERM " << n.c << ' ' << n.n;
        for (auto child : n.ch) std::cout << ' ' << child;
        std::cout << '\n';
    }
    return 0;
}

int main(int argc, const char** argv) {
    const auto [graph, wrappers] = parse_egglog_json();
    if (argc == 1) {
        readout(graph, wrappers);
        return 0;
    }
    if (argc != 2) return 2;
    return run_tiger(graph, std::stoi(argv[1]));
}
