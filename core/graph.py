"""Weighted Indian rice logistics graph with Dijkstra (shortest/fastest/cheapest) and BFS."""

from __future__ import annotations

import heapq
from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Literal, Optional, Tuple

RouteMetric = Literal["distance", "time", "cost"]


@dataclass(frozen=True)
class LogisticsNode:
    """Warehouse or delivery hub node in India."""

    node_id: str
    name: str
    city: str
    state: str
    node_type: str  # "warehouse" or "hub"
    svg_x: float
    svg_y: float


@dataclass(frozen=True)
class LogisticsEdge:
    """Undirected weighted transport corridor between two Indian nodes."""

    source: str
    target: str
    distance_km: float
    travel_hours: float
    cost_per_ton_inr: float
    highway: str = ""


@dataclass(frozen=True)
class RouteResult:
    """Result of a Dijkstra shortest/fastest/cheapest route query."""

    found: bool
    metric: RouteMetric
    path: List[str]
    total_distance_km: float
    total_hours: float
    total_cost_per_ton_inr: float
    hops: int
    segments: List[LogisticsEdge]


class IndiaLogisticsGraph:
    """Weighted graph of rice warehouses and regional delivery hubs across India."""

    def __init__(self) -> None:
        self.nodes: Dict[str, LogisticsNode] = {}
        self.adjacency: Dict[str, List[LogisticsEdge]] = {}

    def clear(self) -> None:
        self.nodes.clear()
        self.adjacency.clear()

    def add_node(self, node: LogisticsNode) -> None:
        self.nodes[node.node_id] = node
        self.adjacency.setdefault(node.node_id, [])

    def add_edge(
        self,
        source: str,
        target: str,
        distance_km: float,
        travel_hours: float,
        cost_per_ton_inr: float,
        highway: str = "",
        bidirectional: bool = True,
    ) -> None:
        if source not in self.nodes or target not in self.nodes:
            raise KeyError(f"Both nodes '{source}' and '{target}' must exist before adding edge.")
        edge = LogisticsEdge(
            source=source,
            target=target,
            distance_km=float(distance_km),
            travel_hours=float(travel_hours),
            cost_per_ton_inr=float(cost_per_ton_inr),
            highway=highway,
        )
        self.adjacency[source].append(edge)
        if bidirectional:
            rev = LogisticsEdge(
                source=target,
                target=source,
                distance_km=float(distance_km),
                travel_hours=float(travel_hours),
                cost_per_ton_inr=float(cost_per_ton_inr),
                highway=highway,
            )
            self.adjacency[target].append(rev)

    @staticmethod
    def _edge_weight(edge: LogisticsEdge, metric: RouteMetric) -> float:
        if metric == "distance":
            return edge.distance_km
        if metric == "time":
            return edge.travel_hours
        if metric == "cost":
            return edge.cost_per_ton_inr
        raise ValueError(f"Unsupported route metric '{metric}'. Choose 'distance', 'time', or 'cost'.")

    def dijkstra(self, start: str, end: str, metric: RouteMetric = "distance") -> RouteResult:
        """Compute optimal route between start and end using Dijkstra's algorithm."""
        if start not in self.nodes or end not in self.nodes:
            return RouteResult(
                found=False,
                metric=metric,
                path=[],
                total_distance_km=0.0,
                total_hours=0.0,
                total_cost_per_ton_inr=0.0,
                hops=0,
                segments=[],
            )
        if start == end:
            return RouteResult(
                found=True,
                metric=metric,
                path=[start],
                total_distance_km=0.0,
                total_hours=0.0,
                total_cost_per_ton_inr=0.0,
                hops=0,
                segments=[],
            )

        dist: Dict[str, float] = {start: 0.0}
        prev_edge: Dict[str, LogisticsEdge] = {}
        pq: List[Tuple[float, str]] = [(0.0, start)]
        visited: set[str] = set()

        while pq:
            current_cost, current_node = heapq.heappop(pq)
            if current_node in visited:
                continue
            visited.add(current_node)
            if current_node == end:
                break

            for edge in self.adjacency.get(current_node, []):
                if edge.target in visited:
                    continue
                weight = self._edge_weight(edge, metric)
                candidate = current_cost + weight
                if candidate < dist.get(edge.target, float("inf")):
                    dist[edge.target] = candidate
                    prev_edge[edge.target] = edge
                    heapq.heappush(pq, (candidate, edge.target))

        if end not in prev_edge:
            return RouteResult(
                found=False,
                metric=metric,
                path=[],
                total_distance_km=0.0,
                total_hours=0.0,
                total_cost_per_ton_inr=0.0,
                hops=0,
                segments=[],
            )

        segments: List[LogisticsEdge] = []
        path: List[str] = [end]
        cursor = end
        while cursor != start:
            edge = prev_edge[cursor]
            segments.append(edge)
            cursor = edge.source
            path.append(cursor)
        path.reverse()
        segments.reverse()

        return RouteResult(
            found=True,
            metric=metric,
            path=path,
            total_distance_km=round(sum(s.distance_km for s in segments), 2),
            total_hours=round(sum(s.travel_hours for s in segments), 2),
            total_cost_per_ton_inr=round(sum(s.cost_per_ton_inr for s in segments), 2),
            hops=len(segments),
            segments=segments,
        )

    def bfs_reachable(self, start: str, max_hops: Optional[int] = None) -> List[Tuple[str, int]]:
        """Return reachable nodes from start using BFS, as (node_id, hop_count) sorted by hops."""
        if start not in self.nodes:
            return []
        visited: Dict[str, int] = {start: 0}
        queue: Deque[str] = deque([start])
        result: List[Tuple[str, int]] = [(start, 0)]

        while queue:
            current = queue.popleft()
            hops = visited[current]
            if max_hops is not None and hops >= max_hops:
                continue
            for edge in self.adjacency.get(current, []):
                if edge.target not in visited:
                    visited[edge.target] = hops + 1
                    queue.append(edge.target)
                    result.append((edge.target, hops + 1))
        return result


def build_default_india_network() -> IndiaLogisticsGraph:
    """Construct the default Indian rice logistics network (6 rice warehouses + 8 delivery hubs)."""
    graph = IndiaLogisticsGraph()

    # 6 Major Rice Warehouses across India's rice-producing & consumption belts
    # SVG canvas coordinate space: 0..800 (width), 0..900 (height) aligned to India outline
    nodes = [
        LogisticsNode("WH-LDH", "Ludhiana Grain Silo", "Ludhiana", "Punjab", "warehouse", 255, 195),
        LogisticsNode("WH-KRN", "Karnal Paddy Depot", "Karnal", "Haryana", "warehouse", 280, 232),
        LogisticsNode("WH-RPR", "Raipur Rice Vault", "Raipur", "Chhattisgarh", "warehouse", 425, 455),
        LogisticsNode("WH-BZA", "Vijayawada Delta Silo", "Vijayawada", "Andhra Pradesh", "warehouse", 390, 625),
        LogisticsNode("WH-TNJ", "Thanjavur Cauvery Depot", "Thanjavur", "Tamil Nadu", "warehouse", 345, 775),
        LogisticsNode("WH-BWN", "Bardhaman Bengal Silo", "Bardhaman", "West Bengal", "warehouse", 565, 415),
        # 8 Regional Delivery Hubs across India
        LogisticsNode("HUB-DEL", "Delhi NCR Hub", "New Delhi", "Delhi", "hub", 288, 265),
        LogisticsNode("HUB-JAI", "Jaipur West Hub", "Jaipur", "Rajasthan", "hub", 230, 325),
        LogisticsNode("HUB-LKO", "Lucknow Central Hub", "Lucknow", "Uttar Pradesh", "hub", 385, 315),
        LogisticsNode("HUB-PAT", "Patna East Hub", "Patna", "Bihar", "hub", 495, 345),
        LogisticsNode("HUB-CCU", "Kolkata Port Hub", "Kolkata", "West Bengal", "hub", 592, 435),
        LogisticsNode("HUB-BOM", "Mumbai JNPT Hub", "Mumbai", "Maharashtra", "hub", 185, 535),
        LogisticsNode("HUB-HYD", "Hyderabad Deccan Hub", "Hyderabad", "Telangana", "hub", 325, 585),
        LogisticsNode("HUB-BLR", "Bengaluru South Hub", "Bengaluru", "Karnataka", "hub", 300, 710),
    ]
    for node in nodes:
        graph.add_node(node)

    # Corridors: (src, dst, distance_km, travel_hours, cost_per_ton_inr, highway)
    edges = [
        ("WH-LDH", "WH-KRN", 185, 3.8, 720, "NH-44"),
        ("WH-KRN", "HUB-DEL", 125, 2.6, 540, "NH-44"),
        ("WH-LDH", "HUB-JAI", 460, 8.5, 1650, "NH-52"),
        ("HUB-DEL", "HUB-JAI", 275, 5.2, 1020, "NH-48"),
        ("HUB-DEL", "HUB-LKO", 510, 8.8, 1780, "Agra-LKO Exp"),
        ("HUB-LKO", "HUB-PAT", 530, 10.5, 1890, "NH-27"),
        ("HUB-PAT", "WH-BWN", 450, 9.2, 1640, "NH-19"),
        ("WH-BWN", "HUB-CCU", 105, 2.4, 480, "NH-19"),
        ("WH-BWN", "WH-RPR", 720, 14.5, 2520, "NH-49"),
        ("HUB-LKO", "WH-RPR", 760, 15.0, 2650, "NH-30"),
        ("HUB-JAI", "HUB-BOM", 1140, 19.5, 3780, "NH-48"),
        ("WH-RPR", "HUB-BOM", 1090, 19.0, 3620, "NH-53"),
        ("WH-RPR", "HUB-HYD", 660, 12.2, 2240, "NH-30/NH-44"),
        ("WH-RPR", "WH-BZA", 740, 13.8, 2490, "NH-16"),
        ("HUB-CCU", "WH-BZA", 1190, 21.0, 3950, "NH-16"),
        ("HUB-BOM", "HUB-HYD", 710, 12.8, 2420, "NH-65"),
        ("HUB-BOM", "HUB-BLR", 985, 17.2, 3290, "NH-48"),
        ("HUB-HYD", "WH-BZA", 275, 5.0, 980, "NH-65"),
        ("HUB-HYD", "HUB-BLR", 570, 9.8, 1920, "NH-44"),
        ("WH-BZA", "HUB-BLR", 660, 11.6, 2210, "NH-44"),
        ("WH-BZA", "WH-TNJ", 715, 12.8, 2380, "NH-16/NH-32"),
        ("HUB-BLR", "WH-TNJ", 395, 7.5, 1420, "NH-44/NH-83"),
    ]
    for src, dst, dist_km, hours, cost_ton, hwy in edges:
        graph.add_edge(src, dst, dist_km, hours, cost_ton, highway=hwy)

    return graph
