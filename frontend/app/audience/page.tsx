'use client';

import { Suspense, useEffect, useState } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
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
import { API_URL } from '@/lib/config';

const reactions = [
  { id: 'speed_up', label: 'Speed Up', icon: '↑' },
  { id: 'slow_down', label: 'Slow Down', icon: '↓' },
  { id: 'show_code', label: 'Show Code', icon: '{ }' },
  { id: 'lost', label: "I'm Lost", icon: '!' },
];

function AudienceContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const code = searchParams.get('code');
  const [socket, setSocket] = useState<Socket | null>(null);
  const [question, setQuestion] = useState('');
  const [sessionEnded, setSessionEnded] = useState(false);
  const [sessionName, setSessionName] = useState('');
  const [reactionCooldown, setReactionCooldown] = useState(false);
  const [messageCooldown, setMessageCooldown] = useState(false);

  useEffect(() => {
    if (!code) {
      router.push('/');
      return;
    }

    // Fetch session name
    fetch(`${API_URL}/api/session/join/${code}`)
      .then(res => res.json())
      .then(data => setSessionName(data.name || 'Presentation'))
      .catch(() => setSessionName('Presentation'));

    const newSocket = io(API_URL, {
      query: { sessionCode: code, role: 'audience' },
    });

    newSocket.on('session_ended', () => {
      setSessionEnded(true);
    });

    setSocket(newSocket);

    return () => {
      newSocket.close();
    };
  }, [code, router]);

  const handleReaction = (reactionId: string) => {
    if (socket && !reactionCooldown) {
      socket.emit('reaction', { type: reactionId });
      setReactionCooldown(true);
      setTimeout(() => setReactionCooldown(false), 2000); // 2 second cooldown
    }
  };

  const handleSendQuestion = () => {
    if (socket && question.trim() && !messageCooldown) {
      socket.emit('question', { text: question });
      setQuestion('');
      setMessageCooldown(true);
      setTimeout(() => setMessageCooldown(false), 3000); // 3 second cooldown
    }
  };

  if (!code) {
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
                onClick={() => router.push('/')}
                className="rounded-xl font-medium"
              >
                Exit Session
              </Button>
            </div>
          </div>
        </div>
      </nav>

      {/* Main Content */}
      <div className="max-w-2xl mx-auto p-6 space-y-6">
        <Card className="p-8 border border-border bg-card rounded-2xl">

          <div className="space-y-6">
            <div>
              <h2 className="text-xl font-semibold mb-4 text-foreground">Quick Reactions</h2>
              <div className="grid grid-cols-2 gap-4">
                {reactions.map((reaction) => (
                  <Button
                    key={reaction.id}
                    onClick={() => handleReaction(reaction.id)}
                    disabled={reactionCooldown}
                    className="h-28 text-lg flex flex-col gap-3 bg-secondary text-secondary-foreground hover:bg-primary hover:text-primary-foreground transition-all duration-200 border border-border rounded-xl font-medium disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    <span className="text-4xl font-bold">{reaction.icon}</span>
                    <span>{reaction.label}</span>
                  </Button>
                ))}
              </div>
            </div>

            <div>
              <h2 className="text-xl font-semibold mb-4 text-foreground">Ask a Question</h2>
              <div className="flex gap-3">
                <Input
                  placeholder="Type your question..."
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && !messageCooldown && handleSendQuestion()}
                  disabled={messageCooldown}
                  className="border border-border bg-input text-foreground rounded-xl disabled:opacity-50"
                />
                <Button 
                  onClick={handleSendQuestion} 
                  disabled={messageCooldown}
                  className="bg-primary text-primary-foreground hover:bg-primary/90 rounded-xl px-6 font-medium disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {messageCooldown ? 'Wait...' : 'Send'}
                </Button>
              </div>
            </div>
          </div>
        </Card>
      </div>

      <Dialog open={sessionEnded} onOpenChange={() => {}}>
        <DialogContent className="bg-card border-border rounded-2xl">
          <DialogHeader>
            <DialogTitle className="text-foreground">Session Ended</DialogTitle>
            <DialogDescription className="text-muted-foreground">
              The presenter has ended this session.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button 
              onClick={() => router.push('/')}
              className="bg-primary text-primary-foreground hover:bg-primary/90 rounded-xl"
            >
              Return to Home
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default function AudiencePage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-background flex items-center justify-center">
      <div className="text-foreground">Loading...</div>
    </div>}>
      <AudienceContent />
    </Suspense>
  );
}
