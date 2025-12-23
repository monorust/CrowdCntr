'use client';

import { Suspense, useEffect, useState } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { io, Socket } from 'socket.io-client';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { API_URL } from '@/lib/config';

interface ReactionCounts {
  speed_up: number;
  slow_down: number;
  show_code: number;
  lost: number;
}

interface TimeSeriesData {
  time: string;
  total: number;
}

interface EmotionStats {
  interested: number;
  confused: number;
  frustrated: number;
  excited: number;
  summary: string;
}

function PresenterContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const code = searchParams.get('code');
  const token = searchParams.get('token');
  const [socket, setSocket] = useState<Socket | null>(null);
  const [showEndDialog, setShowEndDialog] = useState(false);
  const [sessionName, setSessionName] = useState('');
  const [reactionCounts, setReactionCounts] = useState<ReactionCounts>({
    speed_up: 0,
    slow_down: 0,
    show_code: 0,
    lost: 0,
  });
  const [timeSeriesData, setTimeSeriesData] = useState<TimeSeriesData[]>([]);
  const [alert, setAlert] = useState('');
  const [topQuestions, setTopQuestions] = useState<string[]>([]);
  const [emotionStats, setEmotionStats] = useState<EmotionStats | null>(null);

  useEffect(() => {
    if (!code || !token) {
      router.push('/');
      return;
    }

    // Validate token from sessionStorage
    const storedToken = sessionStorage.getItem(`presenter_${code}`);
    if (!storedToken || storedToken !== token) {
      console.error('Invalid or missing presenter token');
      router.push('/');
      return;
    }

    // Fetch session name
    fetch(`${API_URL}/api/session/join/${code}`)
      .then(res => res.json())
      .then(data => setSessionName(data.name || 'Presentation'))
      .catch(() => setSessionName('Presentation'));

    const newSocket = io(API_URL, {
      query: { 
        sessionCode: code, 
        role: 'presenter',
        presenterToken: token 
      },
    });

    newSocket.on('reaction_update', (data: ReactionCounts) => {
      setReactionCounts(data);
    });

    newSocket.on('timeseries_update', (data: TimeSeriesData[]) => {
      setTimeSeriesData(data);
    });

    newSocket.on('alert', (data: { message: string }) => {
      setAlert(data.message);
    });

    newSocket.on('top_questions', (data: { questions: string[] }) => {
      setTopQuestions(data.questions);
    });

    newSocket.on('emotion_stats', (data: any) => {
      setEmotionStats(data);
    });

    setSocket(newSocket);

    return () => {
      newSocket.close();
    };
  }, [code, token, router]);

  const handleEndSession = async () => {
    if (!code) return;
    
    try {
      await fetch(`${API_URL}/api/session/end/${code}`, {
        method: 'POST',
      });
      
      // Clear token from sessionStorage
      sessionStorage.removeItem(`presenter_${code}`);
      
      router.push('/');
    } catch (err) {
      console.error('Failed to end session');
    }
  };

  if (!code || !token) {
    return null;
  }

  return (
    <div className="min-h-screen bg-background">
      {/* Navbar */}
      <nav className="bg-card border-b border-border">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex justify-between items-center">
            <div className="flex items-center gap-4">
              <h1 className="text-2xl font-bold text-foreground">{sessionName}</h1>
            </div>
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2 bg-secondary px-4 py-2 rounded-xl">
                <span className="text-sm text-secondary-foreground font-medium">Code:</span>
                <code className="text-sm font-bold text-primary">{code}</code>
              </div>
              <Button
                size="sm"
                className="bg-primary text-primary-foreground hover:bg-primary/90 rounded-xl font-medium"
                onClick={() => {
                  navigator.clipboard.writeText(code);
                }}
              >
                Copy Code
              </Button>
              <Button 
                variant="destructive" 
                onClick={() => setShowEndDialog(true)}
                className="rounded-xl font-medium"
              >
                End Session
              </Button>
            </div>
          </div>
        </div>
      </nav>

      {/* Main Content */}
      <div className="max-w-7xl mx-auto p-6 space-y-6">
        {/* Top Row - Shorter */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Card className="p-4 border border-border bg-card rounded-2xl">
            <h2 className="text-base font-semibold mb-2 text-foreground">Reaction Counts</h2>
            <div className="grid grid-cols-2 gap-2">
              <div className="text-center p-2 bg-secondary rounded-lg border border-border">
                <div className="text-2xl mb-0.5 font-bold text-secondary-foreground">↑</div>
                <div className="text-xl font-bold text-primary">{reactionCounts.speed_up}</div>
                <div className="text-[10px] text-secondary-foreground mt-0.5">Speed Up</div>
              </div>
              <div className="text-center p-2 bg-secondary rounded-lg border border-border">
                <div className="text-2xl mb-0.5 font-bold text-secondary-foreground">↓</div>
                <div className="text-xl font-bold text-primary">{reactionCounts.slow_down}</div>
                <div className="text-[10px] text-secondary-foreground mt-0.5">Slow Down</div>
              </div>
              <div className="text-center p-2 bg-secondary rounded-lg border border-border">
                <div className="text-xl mb-0.5 font-bold text-secondary-foreground">&#123; &#125;</div>
                <div className="text-xl font-bold text-primary">{reactionCounts.show_code}</div>
                <div className="text-[10px] text-secondary-foreground mt-0.5">Show Code</div>
              </div>
              <div className="text-center p-2 bg-secondary rounded-lg border border-border">
                <div className="text-2xl mb-0.5 font-bold text-secondary-foreground">!</div>
                <div className="text-xl font-bold text-primary">{reactionCounts.lost}</div>
                <div className="text-[10px] text-secondary-foreground mt-0.5">I'm Lost</div>
              </div>
            </div>
          </Card>

          <Card className="p-4 border border-border bg-card rounded-2xl">
            <h2 className="text-base font-semibold mb-2 text-foreground">Reaction Trend</h2>
            <div className="bg-secondary/50 rounded-xl p-2 border border-primary/20 h-50 flex items-center justify-center">
              <ResponsiveContainer width="100%" height={190}>
                <LineChart data={timeSeriesData} margin={{ right: 30, top: 15}}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#ffd700" strokeOpacity={0.1} />
                  <XAxis 
                    dataKey="time" 
                    stroke="#ffd700"
                    tick={false}
                  />
                  <YAxis 
                    stroke="#ffd700" 
                    style={{ fontSize: '10px', fill: '#ffd700' }} 
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#1a1a1a',
                      border: '1px solid #ffd700',
                      borderRadius: '12px',
                      color: '#f5f5f5',
                    }}
                    labelStyle={{ color: '#ffd700' }}
                  />
                  <Line 
                    type="monotone" 
                    dataKey="total" 
                    stroke="#ffffff" 
                    strokeWidth={3}
                    dot={{ fill: '#ffffff', r: 3 }}
                    activeDot={{ r: 5, fill: '#ffffff' }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="p-4 border border-border bg-card rounded-2xl">
            <h2 className="text-base font-semibold mb-2 text-foreground">AI Alert</h2>
            <div className="bg-secondary text-secondary-foreground border border-border rounded-xl p-4 h-50 flex items-start overflow-y-auto">
              <p className="text-sm leading-loose whitespace-pre-line">{alert || 'Waiting for audience reactions to provide insights...'}</p>
            </div>
          </Card>
        </div>

        {/* Bottom Row - Longer */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Card className="p-6 border border-border bg-card rounded-2xl h-100">
            <h2 className="text-xl font-semibold mb-5 text-foreground">Top Questions</h2>
            <div className="space-y-4">
              {topQuestions.length > 0 ? (
                topQuestions.map((q, i) => (
                  <div key={i} className="p-5 bg-secondary text-secondary-foreground rounded-xl border border-border">
                    <span className="font-bold text-primary text-lg">#{i + 1}</span> 
                    <span className="ml-2 text-base">{q}</span>
                  </div>
                ))
              ) : (
                <p className="text-muted-foreground text-sm">No questions yet</p>
              )}
            </div>
          </Card>

          <Card className="p-6 border border-border bg-card rounded-2xl h-100">
            <h2 className="text-xl font-semibold mb-5 text-foreground">Audience Emotions</h2>
            {emotionStats ? (
              <div className="space-y-6">
                {/* Top Row - 4 Emotion Blocks */}
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <div className="text-center p-4 bg-secondary rounded-xl border border-border">
                    <div className="text-2xl mb-2">🤔</div>
                    <div className="text-3xl font-bold text-primary">{emotionStats.interested}%</div>
                    <div className="text-xs text-secondary-foreground mt-1">Interested</div>
                  </div>
                  <div className="text-center p-4 bg-secondary rounded-xl border border-border">
                    <div className="text-2xl mb-2">😕</div>
                    <div className="text-3xl font-bold text-primary">{emotionStats.confused}%</div>
                    <div className="text-xs text-secondary-foreground mt-1">Confused</div>
                  </div>
                  <div className="text-center p-4 bg-secondary rounded-xl border border-border">
                    <div className="text-2xl mb-2">😤</div>
                    <div className="text-3xl font-bold text-primary">{emotionStats.frustrated}%</div>
                    <div className="text-xs text-secondary-foreground mt-1">Frustrated</div>
                  </div>
                  <div className="text-center p-4 bg-secondary rounded-xl border border-border">
                    <div className="text-2xl mb-2">🤩</div>
                    <div className="text-3xl font-bold text-primary">{emotionStats.excited}%</div>
                    <div className="text-xs text-secondary-foreground mt-1">Excited</div>
                  </div>
                </div>
                
                {/* Bottom Row - Analysis */}
                <div className="bg-secondary text-secondary-foreground rounded-xl p-5 border border-border h-30">
                  <h3 className="text-sm font-semibold mb-3 text-foreground">AI Analysis</h3>
                  <p className="text-sm leading-relaxed">{emotionStats.summary || 'Analyzing audience emotions...'}</p>
                </div>
              </div>
            ) : (
              <p className="text-muted-foreground text-sm">Analyzing emotions...</p>
            )}
          </Card>
        </div>
      </div>

      <Dialog open={showEndDialog} onOpenChange={setShowEndDialog}>
        <DialogContent className="bg-card border-border rounded-2xl">
          <DialogHeader>
            <DialogTitle className="text-foreground">End Session</DialogTitle>
            <DialogDescription className="text-muted-foreground">
              Are you sure you want to end this session? All participants will be disconnected.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button 
              variant="outline" 
              onClick={() => setShowEndDialog(false)}
              className="rounded-xl border-border"
            >
              Cancel
            </Button>
            <Button 
              variant="destructive" 
              onClick={handleEndSession}
              className="rounded-xl"
            >
              End Session
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default function PresenterPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-background flex items-center justify-center">
      <div className="text-foreground">Loading...</div>
    </div>}>
      <PresenterContent />
    </Suspense>
  );
}
