//! The Rust worker. It has one task, `plan_trip`, and Python calls it.

use rustvello::prelude::*;
use serde::{Deserialize, Serialize};

/// The fields are the ones that Python sends.
#[derive(Clone, Debug, Serialize, Deserialize)]
struct Stop {
    name: String,
    x: i32,
    y: i32,
}

#[derive(Serialize, Deserialize)]
struct Trip {
    blocks: u32,
    stops: Vec<String>,
}

/// The blocks of the best trip so far, and the order of its stops.
type Best = (u32, Vec<usize>);

/// `blocking` because it keeps a processor core busy: the worker stays free for its heartbeat.
#[rustvello::task(module = "planner", blocking = true)]
fn plan_trip(stops: Vec<Stop>) -> Trip {
    println!("Rust: plan a trip, {} stops", stops.len());
    let mut best: Best = (u32::MAX, vec![]);
    try_every_order(&stops, &mut vec![], 0, &mut best);
    let (blocks, order) = best;
    Trip {
        blocks,
        stops: order.iter().map(|&stop| stops[stop].name.clone()).collect(),
    }
}

/// Blocks to walk from one point of the city map to another.
fn blocks(from: (i32, i32), to: (i32, i32)) -> u32 {
    from.0.abs_diff(to.0) + from.1.abs_diff(to.1)
}

/// A trip starts and ends at the shop, (0, 0).
/// Gives up on an order as soon as it cannot be shorter than the best one so far.
fn try_every_order(stops: &[Stop], order: &mut Vec<usize>, walked: u32, best: &mut Best) {
    let position = |stop: usize| (stops[stop].x, stops[stop].y);
    let here = order.last().map_or((0, 0), |&stop| position(stop));
    let with_way_home = walked + blocks(here, (0, 0));
    if with_way_home >= best.0 {
        return;
    }
    if order.len() == stops.len() {
        *best = (with_way_home, order.clone());
        return;
    }
    for next in 0..stops.len() {
        if !order.contains(&next) {
            order.push(next);
            try_every_order(stops, order, walked + blocks(here, position(next)), best);
            order.pop();
        }
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    // The same name and the same database as in tasks.py
    let db = std::env::var("DELIVERIES_DB").unwrap_or_else(|_| "../deliveries.db".into());
    let app = Rustvello::builder()
        .from_env()
        .app_id("deliveries")
        .sqlite(&db, "deliveries")
        .auto_discover_tasks()
        .build()
        .await?;
    app.into_runner().run().await?;
    Ok(())
}
