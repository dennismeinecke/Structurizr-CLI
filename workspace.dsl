workspace "Algorithmic Futures Trading Platform" "Reference Architecture-as-Code model. The model is the source of truth; diagrams are generated views." {

    !identifiers hierarchical

    model {

        trader = person "Trading Operator" "Runs the platform, reviews confirmed signals, and holds the manual kill switch." {
            properties {
                "owner" "DRM Consulting"
            }
        }

        platform = softwareSystem "Trading Platform" "Generates, confirms, and executes systematic futures signals across ES, NQ, RTY, NKD, ETH, and NIFTY." {
            properties {
                "owner"       "DRM Consulting"
                "criticality" "tier-2"
                "adr"         "ADR-001"
            }

            marketData = container "Market Data Ingestor" "Subscribes to real-time bars and reconciles historical gaps on startup." "Python 3.13, ib_insync" {
                properties {
                    "owner"       "DRM Consulting"
                    "criticality" "tier-2"
                }
            }

            signalEngine = container "Signal Engine" "Produces directional signals from trained models on each bar close." "Python 3.13, scikit-learn" {
                properties {
                    "owner"       "DRM Consulting"
                    "criticality" "tier-2"
                }

                featureBuilder = component "Feature Builder" "Derives model features from raw bars." "Python"
                inference = component "Inference Runner" "Scores the active model version and emits a raw signal." "Python"
                confirmation = component "Confirmation Rules" "Applies deterministic filters before a signal is publishable." "Python"
                modelLoader = component "Model Loader" "Resolves and pins the active model version at startup." "Python"
            }

            riskGuard = container "Risk Guard" "Enforces position, loss, and exposure limits. Can halt trading independently of the engine." "Python 3.13" {
                properties {
                    "owner"       "DRM Consulting"
                    "criticality" "tier-1"
                }
            }

            executionGateway = container "Execution Gateway" "Translates confirmed signals into bracket orders and tracks fills." "Python 3.13, ib_insync" {
                properties {
                    "owner"       "DRM Consulting"
                    "criticality" "tier-1"
                }
            }

            api = container "Platform API" "Serves signal state, positions, and control endpoints to the dashboard." "Flask" {
                properties {
                    "owner"       "DRM Consulting"
                    "criticality" "tier-2"
                }
            }

            dashboard = container "Signal Confirmation Dashboard" "Where the operator reviews pending signals and confirms or rejects them." "React" {
                properties {
                    "owner"       "DRM Consulting"
                    "criticality" "tier-2"
                }
            }

            briefScheduler = container "Morning Brief Scheduler" "Assembles the overnight summary and dispatches it at 05:15 MST." "Python 3.13, APScheduler" {
                properties {
                    "owner"       "DRM Consulting"
                    "criticality" "tier-3"
                }
            }

            marketStore = container "Market Data Store" "Bars, features, and derived series." "PostgreSQL 16" {
                tags "Data Store"
                properties {
                    "owner"              "DRM Consulting"
                    "criticality"        "tier-2"
                    "dataClassification" "internal"
                }
            }

            tradeStore = container "Trade Ledger" "Orders, fills, positions, and realised P&L." "PostgreSQL 16" {
                tags "Data Store"
                properties {
                    "owner"              "DRM Consulting"
                    "criticality"        "tier-1"
                    "dataClassification" "confidential"
                }
            }

            modelRegistry = container "Model Registry" "Versioned model artifacts and their training metadata." "Filesystem, MLflow layout" {
                tags "Data Store"
                properties {
                    "owner"              "DRM Consulting"
                    "criticality"        "tier-2"
                    "dataClassification" "internal"
                }
            }
        }

        broker = softwareSystem "Interactive Brokers TWS" "Broker gateway for market data and order routing." {
            tags "External"
            properties {
                "owner"       "Interactive Brokers"
                "criticality" "tier-1"
            }
        }

        twilio = softwareSystem "Twilio WhatsApp API" "Delivers the morning brief to the operator's phone." {
            tags "External"
            properties {
                "owner"       "Twilio"
                "criticality" "tier-3"
            }
        }

        # --- people to system ---
        trader -> platform.dashboard "Reviews and confirms pending signals" "HTTPS" {
            properties {
                "adr" "ADR-002"
            }
        }
        trader -> platform.riskGuard "Triggers the manual halt" "HTTPS" {
            properties {
                "adr" "ADR-002"
            }
        }

        # --- inside the boundary ---
        platform.marketData -> platform.marketStore "Writes reconciled bars" "SQL/TCP"
        platform.signalEngine -> platform.marketStore "Reads bars and features" "SQL/TCP"
        platform.signalEngine -> platform.modelRegistry "Loads the pinned model version" "Filesystem"
        platform.signalEngine -> platform.riskGuard "Submits candidate signals for limit checks" "In-process call"
        platform.riskGuard -> platform.tradeStore "Reads open positions and daily loss" "SQL/TCP"
        platform.riskGuard -> platform.executionGateway "Releases approved signals" "In-process call"
        platform.executionGateway -> platform.tradeStore "Records orders and fills" "SQL/TCP"
        platform.api -> platform.tradeStore "Reads positions and P&L" "SQL/TCP"
        platform.api -> platform.riskGuard "Issues halt and resume commands" "In-process call"
        platform.dashboard -> platform.api "Reads state and posts confirmations" "JSON/HTTPS"
        platform.briefScheduler -> platform.tradeStore "Reads overnight activity" "SQL/TCP"

        platform.signalEngine.featureBuilder -> platform.signalEngine.inference "Supplies the feature vector" "In-process call"
        platform.signalEngine.modelLoader -> platform.signalEngine.inference "Provides the pinned model" "In-process call"
        platform.signalEngine.inference -> platform.signalEngine.confirmation "Emits the raw signal" "In-process call"

        # --- boundary crossings: every one carries an ADR reference ---
        platform.marketData -> broker "Subscribes to real-time and historical bars" "TWS API over TCP" {
            properties {
                "adr" "ADR-003"
            }
        }
        platform.executionGateway -> broker "Places bracket orders and receives fills" "TWS API over TCP" {
            properties {
                "adr" "ADR-004"
            }
        }
        platform.briefScheduler -> twilio "Sends the morning brief" "HTTPS/REST" {
            properties {
                "adr" "ADR-005"
            }
        }
    }

    views {

        systemContext platform "SystemContext" "Who uses the platform and what it depends on." {
            include *
            autolayout lr
        }

        container platform "Containers" "Runtime containers and the flow from market data to order." {
            include *
            autolayout lr
        }

        component platform.signalEngine "SignalEngineComponents" "Inside the signal engine." {
            include *
            autolayout lr
        }

        styles {
            element "Person" {
                shape person
                background "#1B3A6B"
                color "#ffffff"
            }
            element "Software System" {
                background "#1B3A6B"
                color "#ffffff"
            }
            element "Container" {
                background "#2E5A9C"
                color "#ffffff"
            }
            element "Component" {
                background "#5B82BE"
                color "#ffffff"
            }
            element "Data Store" {
                shape cylinder
                background "#8C5A00"
                color "#ffffff"
            }
            element "External" {
                background "#6B7280"
                color "#ffffff"
            }
        }
    }
}
