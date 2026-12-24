#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <set>
#include <vector>

struct Box {
    double left, bottom, right, top, height;
    double printed = 0;
    int moves = 0;
};

int main(int argc, char **argv) {
    std::ifstream input("boxes.txt");
    std::vector<Box> boxes;
    Box b;
    while (input >> b.left >> b.bottom >> b.right >> b.top >> b.height)
        boxes.push_back(b);
    if (boxes.empty() || argc != 2) return 1;
    auto file = std::fopen(argv[1], "r");
    if (!file) return 1;
    char line[8192];
    double x = 0, y = 0, z = 0, e = 0, length = 0;
    bool relative = false, skirt = false, started = false;
    int layers = 0, moves = 0, outside = 0;
    size_t index = 0;
    std::set<int> heights;
    while (std::fgets(line, sizeof(line), file)) {
        if (*line == ';') {
            if (!std::strncmp(line, "; FEATURE:", 10) || !std::strncmp(line, ";TYPE:", 6))
                skirt = std::strstr(line, "Skirt") || std::strstr(line, "SKIRT");
            if (!std::strncmp(line, ";LAYER_CHANGE", 13) || !std::strncmp(line, "; CHANGE_LAYER", 14)
                || !std::strncmp(line, ";LAYER:", 7) || !std::strncmp(line, "; LAYER ", 8)) ++layers;
            if (layers || !std::strncmp(line, "; Change Object", 15)) started = true;
            continue;
        }
        if (*line == 'M') {
            if (std::atoi(line+1) == 82) relative = false;
            if (std::atoi(line+1) == 83) relative = true;
            continue;
        }
        if (*line != 'G') continue;
        char *p;
        int op = std::strtol(line+1, &p, 10);
        if (op > 3 && op != 92) continue;
        double delta = 0;
        bool xy = false;
        while (*p && *p != ';') {
            char key = *p++;
            if (key == 'E') {
                double value = std::strtod(p, &p);
                delta = relative && op != 92 ? value : value-e;
                e += delta;
            }
            if (key == 'X') { x = std::strtod(p, &p); xy = true; }
            if (key == 'Y') { y = std::strtod(p, &p); xy = true; }
            if (key == 'Z') z = std::strtod(p, &p);
        }
        if (!started || op == 92 || !xy || delta <= 0) continue;
        length += delta;
        ++moves;
        heights.insert(std::lround(z*1000));
        if (skirt) continue;
        for (size_t n = 0; n < boxes.size(); ++n) {
            auto &part = boxes[index];
            if (x >= part.left-0.6 && x <= part.right+0.6 && y >= part.bottom-0.6 && y <= part.top+0.6) {
                part.printed = std::max(part.printed, z);
                ++part.moves;
                break;
            }
            index = (index+1)%boxes.size();
            if (n+1 == boxes.size()) ++outside;
        }
    }
    int covered = 0;
    for (auto &part : boxes) {
        if (part.moves > 10 && std::abs(part.printed - part.height) <= 0.21) ++covered;
        else std::cerr << &part-boxes.data()+1 << " " << part.height << " " << part.printed << " " << part.moves << "\n";
    }
    std::printf("%d %zu %.3f %.6f %d %d %d\n", layers ? layers : int(heights.size()), heights.size(),
        heights.empty() ? 0 : *heights.rbegin()/1000., length*std::acos(-1.)*0.875*0.875, moves, covered, outside);
}
