"use client";

import { useEffect, useRef, useCallback } from "react";
import { getRealtimeClient, RealtimeEvent } from "@/lib/websocket";
import { usePortfolioStore } from "@/stores/portfolio";
import { useDecisionsStore } from "@/stores/decisions";

/**
 * Hook for WebSocket realtime updates
 * Automatically connects to WebSocket and dispatches updates to stores
 */
export function useRealtime() {
  const clientRef = useRef(getRealtimeClient());
  const { updatePosition, fetchPortfolio } = usePortfolioStore();
  const { addDecision, fetchDecisions } = useDecisionsStore();

  // Handle different event types
  const handleEvent = useCallback(
    (event: RealtimeEvent) => {
      switch (event.type) {
        case "quote":
          // Update position with new quote data
          const quoteData = event.data as {
            ticker: string;
            price: number;
            change_pct: number;
          };
          updatePosition(quoteData.ticker, {
            current_price: quoteData.price,
            // Recalculate profit_loss_pct would require cost_price
          });
          break;

        case "decision":
          // New AI decision arrived
          const decisionData = event.data as {
            id: string;
            ticker: string;
            name: string;
            action: "BUY" | "SELL" | "HOLD";
            confidence: number;
            reasoning: {
              summary: string;
              steps?: string[];
            };
            created_at: string;
          };
          addDecision(decisionData);
          break;

        case "trade":
          // Trade executed, refresh portfolio
          console.log("Trade executed:", event.data);
          fetchPortfolio();
          break;

        case "alert":
          // Risk alert
          const alertData = event.data as {
            level: "info" | "warning" | "danger";
            message: string;
          };
          // Could show toast notification here
          console.log(`[${alertData.level.toUpperCase()}] ${alertData.message}`);
          break;

        case "portfolio_update":
          // Portfolio changed, refresh
          fetchPortfolio();
          break;

        default:
          console.log("Unknown event type:", event.type);
      }
    },
    [updatePosition, addDecision, fetchPortfolio]
  );

  useEffect(() => {
    const client = clientRef.current;

    // Connect to WebSocket
    client.connect();

    // Subscribe to all events
    const unsubscribe = client.subscribeAll(handleEvent);

    // Cleanup on unmount
    return () => {
      unsubscribe();
      // Don't disconnect - other components may still need it
    };
  }, [handleEvent]);

  return {
    isConnected: clientRef.current.isConnected,
    client: clientRef.current,
  };
}

/**
 * Hook for subscribing to specific event types
 */
export function useRealtimeEvent(
  eventType: string,
  handler: (data: Record<string, unknown>) => void
) {
  const clientRef = useRef(getRealtimeClient());

  useEffect(() => {
    const client = clientRef.current;
    client.connect();

    const unsubscribe = client.subscribe(eventType, (event) => {
      handler(event.data);
    });

    return () => {
      unsubscribe();
    };
  }, [eventType, handler]);
}
