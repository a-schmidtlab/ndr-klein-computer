// Grid router for two signal layers (F.Cu = 0, B.Cu = 1) with negotiated congestion (the PathFinder algorithm).
//
// Every net is routed with A* (shortest path guided by the remaining distance). At first nets may cross each other. Wherever they
// do, that spot becomes more expensive in the next round, until the nets have "negotiated" who takes the detour and every net has
// its own path. FPGA place-and-route tools solve the same problem in the same way.
//   router input.txt output.txt [rounds] [every] [via radius] [penalty]
// Input (mm): B width height | O kind layers net hole radius shape (obstacles) | N net id class groups | G starts a group | T layers shape
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <queue>
#include <sstream>
#include <string>
#include <vector>
using namespace std;

const double G = 0.05;                              // grid
const double HB[3] = {0.065, 0.10, 0.15};           // half track width per class
double VR[3] = {0.225, 0.25, 0.30};                 // via radius per class
const double CLR = 0.133, CLRV = 0.155, HOLE = 0.26, EDGE = 0.42, SLACK = 0.004;
int W, H, N;

struct Shape { char t; double a[5]; vector<pair<double, double>> p; };   // r: rectangle, s: segment (x1 y1 x2 y2 halfWidth), p: polygon
double segment(double x, double y, double x1, double y1, double x2, double y2) {
    double l = (x2 - x1) * (x2 - x1) + (y2 - y1) * (y2 - y1), t = l == 0 ? 0 : ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / l;
    t = max(0.0, min(1.0, t));
    return hypot(x - x1 - t * (x2 - x1), y - y1 - t * (y2 - y1));
}
double dist(const Shape& f, double x, double y) {
    if (f.t == 'r') return hypot(max({f.a[0] - x, 0.0, x - f.a[2]}), max({f.a[1] - y, 0.0, y - f.a[3]}));
    if (f.t == 's') return max(0.0, segment(x, y, f.a[0], f.a[1], f.a[2], f.a[3]) - f.a[4]);
    bool in = false; double d = 1e9; size_t n = f.p.size();
    for (size_t i = 0, j = n - 1; i < n; j = i++) {
        auto [xi, yi] = f.p[i]; auto [xj, yj] = f.p[j];
        if ((yi > y) != (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) in = !in;
        d = min(d, segment(x, y, xi, yi, xj, yj));
    }
    return in ? 0 : d;
}
void box(const Shape& f, double r, int& x0, int& y0, int& x1, int& y1) {
    double a = 1e9, b = 1e9, c = -1e9, d = -1e9;
    if (f.t == 'r') { a = f.a[0]; b = f.a[1]; c = f.a[2]; d = f.a[3]; }
    else if (f.t == 's') { a = min(f.a[0], f.a[2]) - f.a[4]; c = max(f.a[0], f.a[2]) + f.a[4]; b = min(f.a[1], f.a[3]) - f.a[4]; d = max(f.a[1], f.a[3]) + f.a[4]; }
    else for (auto [x, y] : f.p) { a = min(a, x); c = max(c, x); b = min(b, y); d = max(d, y); }
    x0 = max(0, (int)floor((a - r) / G)); y0 = max(0, (int)floor((b - r) / G)); x1 = min(W - 1, (int)ceil((c + r) / G)); y1 = min(H - 1, (int)ceil((d + r) / G));
}
Shape readShape(istringstream& s) {
    Shape f; s >> f.t;
    if (f.t == 'r') s >> f.a[0] >> f.a[1] >> f.a[2] >> f.a[3];
    else if (f.t == 's') s >> f.a[0] >> f.a[1] >> f.a[2] >> f.a[3] >> f.a[4];
    else { int n; s >> n; for (int i = 0; i < n; i++) { double x, y; s >> x >> y; f.p.push_back({x, y}); } }
    return f;
}
struct Item { Shape f; int layers; };                 // bit mask 1 = F, 2 = B
struct Net { string name; int id, kl; vector<vector<Item>> groups; vector<vector<int>> paths; vector<int> claimT[3], claimV[3]; double extent = 0; };

vector<int16_t> blocked[3], blockedV[3];                  // 0 free, n = net n only, -1 blocked
vector<uint8_t> used[3], usedV[3];                    // number of nets that claim space here
vector<float> hist[3], histV[3];
void block(vector<int16_t>& m, size_t i, int net) { if (m[i] == 0) m[i] = net; else if (m[i] != net) m[i] = -1; }
void rasterize(const Shape& f, double r, vector<int16_t>& m, size_t off, int net) {
    int x0, y0, x1, y1; box(f, r, x0, y0, x1, y1);
    for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) if (dist(f, x * G, y * G) < r) block(m, off + (size_t)y * W + x, net);
}
vector<vector<pair<int, int>>> discs(200);
const vector<pair<int, int>>& disc(double r) {
    int k = (int)lround(r * 200);
    auto& s = discs[k];
    if (s.empty()) { int n = (int)ceil(r / G); for (int y = -n; y <= n; y++) for (int x = -n; x <= n; x++) if (hypot(x * G, y * G) < r) s.push_back({x, y}); }
    return s;
}
vector<int> mark; int stamp = 0;
void claim(Net& n, int sign) {
    for (int k = 0; k < 3; k++) {
        for (int i : n.claimT[k]) used[k][i] += sign;
        for (int i : n.claimV[k]) usedV[k][i] += sign;
    }
}
void computeClaims(Net& n) {                            // space this net denies to track centres and via centres of other nets
    for (int k = 0; k < 3; k++) {
        n.claimT[k].clear(); n.claimV[k].clear();
        for (int kind = 0; kind < 2; kind++) {
            stamp++;
            auto& target = kind ? n.claimV[k] : n.claimT[k];
            auto put = [&](int l, int x, int y, double r) {
                for (auto [dx, dy] : disc(r)) {
                    int a = x + dx, b = y + dy; if (a < 0 || b < 0 || a >= W || b >= H) continue;
                    int i = (kind ? 0 : l * N) + b * W + a;
                    if (mark[i] != stamp) { mark[i] = stamp; target.push_back(i); }
                }
            };
            for (auto& w : n.paths) for (size_t j = 0; j < w.size(); j++) {
                int c = w[j], l = c / N, x = (c % N) % W, y = (c % N) / W;
                bool via = (j && w[j - 1] / N != l) || (j + 1 < w.size() && w[j + 1] / N != l);
                if (!kind) {
                    put(l, x, y, HB[n.kl] + HB[k] + (n.kl == 2 || k == 2 ? CLRV : CLR) + SLACK);
                    if (via) put(l, x, y, VR[n.kl] + HB[k] + CLRV + SLACK);
                } else {
                    put(l, x, y, HB[n.kl] + VR[k] + CLRV + SLACK);
                    if (via) put(l, x, y, max(VR[n.kl] + VR[k] + CLRV, 0.3 + HOLE) + SLACK);
                }
            }
        }
    }
}
vector<float> costTo; vector<int> from; vector<int> visited; int run = 0;
vector<uint8_t> isTarget;
double conflicts;
bool routeNet(Net& n, double factor) {
    n.paths.clear();
    vector<vector<int>> cells(n.groups.size());
    for (size_t g = 0; g < n.groups.size(); g++) for (auto& t : n.groups[g]) {
        int x0, y0, x1, y1; box(t.f, 0.0, x0, y0, x1, y1);
        double margin = t.f.t == 'r' ? min(min(t.f.a[2] - t.f.a[0], t.f.a[3] - t.f.a[1]) / 2 - 0.001, HB[n.kl]) : 0;   // track end completely inside the pad
        for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
            double px = x * G, py = y * G;
            bool within = t.f.t == 'r' ? (px >= t.f.a[0] + margin - 0.026 && px <= t.f.a[2] - margin + 0.026 && py >= t.f.a[1] + margin - 0.026 && py <= t.f.a[3] - margin + 0.026)
                                     : t.f.t == 's' ? segment(px, py, t.f.a[0], t.f.a[1], t.f.a[2], t.f.a[3]) < 0.036 : dist(t.f, px, py) <= 0;
            if (within) for (int l = 0; l < 2; l++) if (t.layers >> l & 1) cells[g].push_back(l * N + y * W + x);
        }
    }
    size_t start = 0;                               // largest group first
    for (size_t g = 1; g < cells.size(); g++) if (n.groups[g].size() > n.groups[start].size()) start = g;
    vector<char> done(cells.size(), 0); done[start] = 1;
    vector<int> tree = cells[start];
    int k = n.kl; bool complete = true;
    for (size_t rest = cells.size() - 1; rest > 0; rest--) {
        int bx0 = W, by0 = H, bx1 = 0, by1 = 0;
        for (size_t g = 0; g < cells.size(); g++) if (!done[g]) for (int c : cells[g]) {
            isTarget[c] = 1; int x = (c % N) % W, y = (c % N) / W; bx0 = min(bx0, x); bx1 = max(bx1, x); by0 = min(by0, y); by1 = max(by1, y);
        }
        run++;
        auto h = [&](int c) { int x = (c % N) % W, y = (c % N) / W; int dx = max({bx0 - x, 0, x - bx1}), dy = max({by0 - y, 0, y - by1});
                              return (float)(max(dx, dy) + 0.4142 * min(dx, dy)); };
        priority_queue<pair<float, int>, vector<pair<float, int>>, greater<>> q;
        for (int c : tree) { costTo[c] = 0; visited[c] = run; from[c] = -1; q.push({h(c), c}); }
        int last = -1;
        while (!q.empty()) {
            auto [f, c] = q.top(); q.pop();
            if (f > costTo[c] + h(c) + 1e-3) continue;
            if (isTarget[c]) { last = c; break; }
            int l = c / N, r = c % N, x = r % W, y = r / W;
            for (int d = 0; d < 9; d++) {
                int z; float cost;
                if (d < 8) {
                    static const int DX[8] = {1, -1, 0, 0, 1, 1, -1, -1}, DY[8] = {0, 0, 1, -1, 1, -1, 1, -1};
                    int a = x + DX[d], b = y + DY[d]; if (a < 0 || b < 0 || a >= W || b >= H) continue;
                    z = l * N + b * W + a; int s = blocked[k][z]; if (s && s != n.id) continue;
                    cost = (d < 4 ? 1.f : 1.4142f) * (1 + hist[k][z]) * (1 + factor * used[k][z]);
                    if (from[c] >= 0 && from[c] / N == l) {   // a bend costs a little, which gives straight tracks
                        int vx = x - (from[c] % N) % W, vy = y - (from[c] % N) / W;
                        if (vx != DX[d] || vy != DY[d]) cost += vx * DX[d] + vy * DY[d] <= 0 ? 6.f : 0.5f;
                    }
                } else {
                    int s = blockedV[k][r]; if (s && s != n.id) continue;
                    z = (1 - l) * N + r; int s2 = blocked[k][z]; if (s2 && s2 != n.id) continue;
                    cost = 24.f * (1 + histV[k][r]) * (1 + factor * usedV[k][r]);
                }
                float candidate = costTo[c] + cost;
                if (visited[z] != run || candidate < costTo[z] - 1e-4) { visited[z] = run; costTo[z] = candidate; from[z] = c; q.push({candidate + h(z), z}); }
            }
        }
        for (size_t g = 0; g < cells.size(); g++) if (!done[g]) for (int c : cells[g]) isTarget[c] = 0;
        if (last < 0) { complete = false; break; }
        vector<int> w; for (int c = last; c >= 0; c = from[c]) w.push_back(c);
        reverse(w.begin(), w.end());
        tree.insert(tree.end(), w.begin(), w.end()); n.paths.push_back(w);
        for (size_t g = 0; g < cells.size(); g++) if (!done[g] && find(cells[g].begin(), cells[g].end(), last) != cells[g].end()) {
            done[g] = 1; tree.insert(tree.end(), cells[g].begin(), cells[g].end()); break;
        }
    }
    computeClaims(n);
    return complete;
}
int main(int argc, char** argv) {
    int every = argc > 4 ? atoi(argv[4]) : 2;        // every this many rounds the nets without conflicts are rerouted as well
    if (argc > 5) VR[0] = atof(argv[5]);
    double penalty = argc > 6 ? atof(argv[6]) : 1.5;   // penalty added per round to contested spots
    ifstream in_(argv[1]); string z; vector<Net> nets; double bw = 0, bh = 0; int rounds = argc > 3 ? atoi(argv[3]) : 60;
    while (getline(in_, z)) {
        istringstream s(z); string a; s >> a;
        if (a == "B") {
            s >> bw >> bh; W = (int)lround(bw / G) + 1; H = (int)lround(bh / G) + 1; N = W * H;
            for (int k = 0; k < 3; k++) { blocked[k].assign(2 * (size_t)N, 0); blockedV[k].assign(N, 0); used[k].assign(2 * (size_t)N, 0); usedV[k].assign(N, 0); hist[k].assign(2 * (size_t)N, 0); histV[k].assign(N, 0);
                for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
                    double d = min({x * G, y * G, bw - x * G, bh - y * G}); size_t i = (size_t)y * W + x;
                    if (d < EDGE + HB[k]) blocked[k][i] = blocked[k][N + i] = -1;
                    if (d < EDGE + VR[k]) blockedV[k][i] = -1;
                } }
        } else if (a == "O") {                      // O kind layers net holeRadius shape;  kind: k copper, p SMD pad (no via inside), v via, x keep-out or hole without copper; upper case: power net with larger clearance
            char kind; int layers, net; double hole; s >> kind >> layers >> net >> hole; Shape f = readShape(s);
            bool power = isupper(kind); kind = tolower(kind);
            for (int k = 0; k < 3; k++) {
                double c = kind == 'x' ? hole : (kind == 'v' || power || k == 2 ? CLRV : CLR);
                for (int l = 0; l < 2; l++) if (layers >> l & 1) rasterize(f, HB[k] + c + SLACK, blocked[k], (size_t)l * N, kind == 'x' ? -1 : net);
                rasterize(f, VR[k] + (kind == 'x' ? hole : CLRV) + SLACK, blockedV[k], 0, kind == 'x' ? -1 : net);
                if (kind == 'p') rasterize(f, VR[k] + 0.03, blockedV[k], 0, -1);
                if (kind != 'x' && hole > 0) { Shape m = f; double mx = f.t == 'r' ? (f.a[0] + f.a[2]) / 2 : f.a[0], my = f.t == 'r' ? (f.a[1] + f.a[3]) / 2 : f.a[1];
                    m.t = 's'; m.a[0] = m.a[2] = mx; m.a[1] = m.a[3] = my; m.a[4] = hole; rasterize(m, 0.15 + HOLE + SLACK, blockedV[k], 0, -1); }
            }
        } else if (a == "N") { Net n; int g; s >> n.name >> n.id >> n.kl >> g; nets.push_back(n); }
        else if (a == "G") nets.back().groups.emplace_back();
        else if (a == "T") { Item t; s >> t.layers; t.f = readShape(s); nets.back().groups.back().push_back(t); }
    }
    mark.assign(2 * (size_t)N, 0); costTo.assign(2 * (size_t)N, 0); from.assign(2 * (size_t)N, 0); visited.assign(2 * (size_t)N, 0); isTarget.assign(2 * (size_t)N, 0);
    for (auto& n : nets) {
        double a = 1e9, b = 1e9, c = 0, d = 0;
        for (auto& g : n.groups) for (auto& t : g) { double x = t.f.t == 'p' ? t.f.p[0].first : t.f.a[0], y = t.f.t == 'p' ? t.f.p[0].second : t.f.a[1]; a = min(a, x); c = max(c, x); b = min(b, y); d = max(d, y); }
        n.extent = c - a + d - b;
    }
    sort(nets.begin(), nets.end(), [](const Net& a, const Net& b) { return a.extent < b.extent; });
    double factor = 0.5; vector<char> ok(nets.size(), 0); size_t contested = 0, pending = 0;
    for (int r = 0; r < rounds; r++) {
        pending = 0;
        for (size_t i = 0; i < nets.size(); i++) {
            Net& n = nets[i];
            if (r) {                                // reroute only nets with a conflict
                bool conflict = !ok[i];
                for (auto& w : n.paths) for (size_t j = 0; j < w.size() && !conflict; j++) {
                    if (used[n.kl][w[j]] > 1) conflict = true;
                    if (j && w[j] / N != w[j - 1] / N && usedV[n.kl][w[j] % N] > 1) conflict = true;
                }
                if (!conflict && r >= 8 && r % every) continue;
                claim(n, -1);
            }
            ok[i] = routeNet(n, factor); claim(n, 1);
            if (!ok[i]) pending++;
        }
        contested = 0;
        for (auto& n : nets) {
            bool conflict = false;
            for (auto& w : n.paths) for (size_t j = 0; j < w.size(); j++) {
                if (used[n.kl][w[j]] > 1) { hist[n.kl][w[j]] += penalty; conflict = true; }
                if (j && w[j] / N != w[j - 1] / N && usedV[n.kl][w[j] % N] > 1) { histV[n.kl][w[j] % N] += penalty; conflict = true; }
            }
            contested += conflict;
        }
        if (r % 5 == 0 || !contested) { cout << "  round " << r + 1 << ": " << contested << " nets in conflict, " << pending << " without a path" << endl; }
        if (!contested) break;
        factor = min(factor * 1.25, 60.0);
    }
    for (size_t i = 0; i < nets.size(); i++) {
        bool conflict = false;
        for (auto& w : nets[i].paths) for (int c : w) if (used[nets[i].kl][c] > 1) conflict = true;
        if (conflict || !ok[i]) cout << "  " << (ok[i] ? "conflict " : "no path ") << nets[i].name << endl;
    }
    ofstream out_(argv[2]);
    for (auto& n : nets) for (auto& w : n.paths) {
        size_t a = 0;
        for (size_t j = 1; j < w.size(); j++) {
            if (w[j] / N != w[j - 1] / N) { out_ << "V " << n.name << " " << (w[j] % N) % W * G << " " << (w[j] % N) / W * G << " " << 2 * VR[n.kl] << "\n"; a = j; continue; }
            if (j + 1 == w.size() || w[j + 1] - w[j] != w[j] - w[j - 1] || w[j + 1] / N != w[j] / N) {
                out_ << "L " << n.name << " " << (w[j] / N ? "B" : "F") << " " << (w[a] % N) % W * G << " " << (w[a] % N) / W * G << " " << (w[j] % N) % W * G << " " << (w[j] % N) / W * G << " " << 2 * HB[n.kl] << "\n"; a = j;
            }
        }
    }
    cout << "  Router: " << nets.size() << " nets, " << contested << " in conflict, " << pending << " without a path" << endl;
    return contested || pending ? 1 : 0;
}
