import { useState } from 'react'
import '../styles/try.css'

function TryPage() {
  const [activeTab, setActiveTab] = useState('chat')

  const tabs = ['chat', 'monitoring', 'workflows', 'deployment']

  return (
    <div className="try-page">
      <nav className="try-nav site-nav" aria-label="Primary navigation">
        <a className="brand" href="/" aria-label="SRA AI home">
          <span className="brand-mark">S</span>
          <span>SRA AI</span>
        </a>
        <div className="nav-links" aria-label="Page sections">
          <a href="/#features">Features</a>
          <a href="/#solutions">Solutions</a>
          <a href="/#docs">Documentation</a>
        </div>
      </nav>

      <div className="try-hero">
        <div className="try-left try-slide-left">
          <h1>Experience SRA AI</h1>
          <p>
            Explore our interactive demo and see how SRA AI orchestrates
            complex AI workflows with production-grade monitoring.
          </p>
        </div>

        <div className="showcase-wrap try-slide-right">
          <div className="workspace-showcase">
            <div className="workspace-tabs">
              {tabs.map((tab) => (
                <button
                  key={tab}
                  className={`${activeTab === tab ? 'active' : ''}`}
                  onClick={() => setActiveTab(tab)}
                >
                  {tab.charAt(0).toUpperCase() + tab.slice(1)}
                </button>
              ))}
            </div>

            <div className="workspace-screen">
              {activeTab === 'chat' && <ChatTabPanel />}
              {activeTab === 'monitoring' && <MonitoringTabPanel />}
              {activeTab === 'workflows' && <WorkflowsTabPanel />}
              {activeTab === 'deployment' && <DeploymentTabPanel />}
            </div>
          </div>

          {[1, 2, 3, 4, 5, 6, 7].map((i) => (
            <div key={i} className={`float-badge float-${i}`}>
              Demo Badge
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

function ChatTabPanel() {
  return (
    <div className="tab-panel">
      <div className="agent-message user-demo">
        What are the top 5 customers by revenue this quarter?
      </div>
      <div className="agent-message ai-demo">
        Based on the Q3 data, the top 5 customers by revenue are: 1) Acme Corp ($2.3M), 2) TechStart
        Inc ($1.8M), 3) Global Systems ($1.5M), 4) Future Labs ($1.2M), 5) InnovateCo ($950K).
      </div>
      <div className="agent-message user-demo">
        Show me their growth trends.
      </div>
      <div className="agent-message ai-demo">
        <span className="strong">Growth Analysis (YoY):</span>
        <br />
        Acme Corp: +23% | TechStart: +18% | Global: +12% | Future: +8% | InnovateCo: +5%
      </div>
    </div>
  )
}

function MonitoringTabPanel() {
  return (
    <div className="tab-panel monitor-demo-panel">
      <div className="live-chart">
        <div>
          <span>API Latency</span>
          <strong>245ms</strong>
        </div>
        <div className="sparkline">
          <span style={{ height: '65%' }} />
          <span style={{ height: '72%' }} />
          <span style={{ height: '58%' }} />
          <span style={{ height: '80%' }} />
          <span style={{ height: '68%' }} />
        </div>
      </div>
      <div className="live-chart">
        <div>
          <span>Token Usage</span>
          <strong>12.4K</strong>
        </div>
        <div className="sparkline">
          <span style={{ height: '55%' }} />
          <span style={{ height: '62%' }} />
          <span style={{ height: '71%' }} />
          <span style={{ height: '48%' }} />
          <span style={{ height: '75%' }} />
        </div>
      </div>
      <div className="live-chart">
        <div>
          <span>Error Rate</span>
          <strong>0.08%</strong>
        </div>
        <div className="sparkline">
          <span style={{ height: '12%' }} />
          <span style={{ height: '8%' }} />
          <span style={{ height: '15%' }} />
          <span style={{ height: '5%' }} />
          <span style={{ height: '10%' }} />
        </div>
      </div>
      <div className="live-chart">
        <div>
          <span>Request Volume</span>
          <strong>1,847</strong>
        </div>
        <div className="sparkline">
          <span style={{ height: '48%' }} />
          <span style={{ height: '65%' }} />
          <span style={{ height: '52%' }} />
          <span style={{ height: '78%' }} />
          <span style={{ height: '70%' }} />
        </div>
      </div>
      <div className="live-chart">
        <div>
          <span>Cache Hit Rate</span>
          <strong>87%</strong>
        </div>
        <div className="sparkline">
          <span style={{ height: '87%' }} />
          <span style={{ height: '85%' }} />
          <span style={{ height: '88%' }} />
          <span style={{ height: '86%' }} />
          <span style={{ height: '89%' }} />
        </div>
      </div>
      <div className="live-chart">
        <div>
          <span>Uptime</span>
          <strong>99.98%</strong>
        </div>
        <div className="sparkline">
          <span style={{ height: '99%' }} />
          <span style={{ height: '99%' }} />
          <span style={{ height: '98%' }} />
          <span style={{ height: '99%' }} />
          <span style={{ height: '99%' }} />
        </div>
      </div>
    </div>
  )
}

function WorkflowsTabPanel() {
  return (
    <div className="tab-panel workflow-demo-panel">
      <div className="big-workflow-node">User Request</div>
      <div className="big-workflow-node">Planner Agent analyzes intent</div>
      <div className="big-workflow-node">Execute tools & APIs</div>
      <div className="big-workflow-node">Aggregate & reason</div>
      <div className="big-workflow-node">Return response</div>
    </div>
  )
}

function DeploymentTabPanel() {
  return (
    <div className="tab-panel">
      <div className="online-status">🟢 All Systems Online</div>
      <div className="deploy-grid">
        <div>
          <span>Deployment Status</span>
          <strong>v2.1.4</strong>
        </div>
        <div>
          <span>Active Replicas</span>
          <strong>8/8</strong>
        </div>
        <div>
          <span>Last Deployment</span>
          <strong>2h ago</strong>
        </div>
      </div>
      <div className="deploy-log">
        <span>✓ Docker images built successfully</span>
        <span>✓ Health checks passed</span>
        <span>✓ Load balancer configured</span>
        <span>✓ Monitoring agents active</span>
      </div>
    </div>
  )
}

export default TryPage
