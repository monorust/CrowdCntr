'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Card } from '@/components/ui/card';
import { API_URL } from '@/lib/config';

export default function Home() {
  const router = useRouter();
  const [sessionName, setSessionName] = useState('');
  const [sessionCode, setSessionCode] = useState('');
  const [error, setError] = useState('');

  const handleCreateSession = async () => {
    if (!sessionName.trim()) {
      setError('Please enter a session name');
      return;
    }
    
    try {
      const response = await fetch(`${API_URL}/api/session/create`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: sessionName }),
      });
      
      const data = await response.json();
      
      // Store presenter token in sessionStorage
      sessionStorage.setItem(`presenter_${data.code}`, data.presenterToken);
      
      // Navigate to presenter view with query params
      router.push(`/presenter?code=${data.code}&token=${data.presenterToken}`);
    } catch (err) {
      setError('Failed to create session');
    }
  };

  const handleJoinSession = async () => {
    if (!sessionCode.trim()) {
      setError('Please enter a session code');
      return;
    }
    
    try {
      const response = await fetch(`${API_URL}/api/session/join/${sessionCode}`);
      
      if (response.ok) {
        router.push(`/audience?code=${sessionCode}`);
      } else {
        setError('Session not found');
      }
    } catch (err) {
      setError('Failed to join session');
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-background p-4">
      <Card className="w-full max-w-md p-10 space-y-8 border border-border bg-card rounded-2xl">
        <div className="text-center space-y-3">
          <h1 className="text-5xl font-bold text-foreground">CrowdCntr</h1>
          <p className="text-muted-foreground text-lg">Interactive presentation platform</p>
        </div>

        <div className="space-y-6">
          <div className="space-y-3">
            <h2 className="text-xl font-semibold text-foreground">Create Session</h2>
            <div className="flex gap-3">
              <Input
                placeholder="Session name"
                value={sessionName}
                onChange={(e) => {
                  setSessionName(e.target.value);
                  setError('');
                }}
                onKeyDown={(e) => e.key === 'Enter' && handleCreateSession()}
                className="border border-border bg-input text-foreground rounded-xl"
              />
              <Button 
                onClick={handleCreateSession} 
                className="whitespace-nowrap bg-primary text-primary-foreground hover:bg-primary/90 rounded-xl px-6 font-medium"
              >
                Create
              </Button>
            </div>
          </div>

          <div className="relative">
            <div className="absolute inset-0 flex items-center">
              <span className="w-full border-t border-border" />
            </div>
            <div className="relative flex justify-center text-sm uppercase">
              <span className="bg-card px-3 text-muted-foreground font-medium">Or</span>
            </div>
          </div>

          <div className="space-y-3">
            <h2 className="text-xl font-semibold text-foreground">Join Session</h2>
            <div className="flex gap-3">
              <Input
                placeholder="Session code"
                value={sessionCode}
                onChange={(e) => {
                  setSessionCode(e.target.value);
                  setError('');
                }}
                onKeyDown={(e) => e.key === 'Enter' && handleJoinSession()}
                className="border border-border bg-input text-foreground rounded-xl"
              />
              <Button 
                onClick={handleJoinSession} 
                className="whitespace-nowrap bg-secondary text-secondary-foreground hover:bg-secondary/80 rounded-xl px-6 font-medium"
              >
                Join
              </Button>
            </div>
          </div>

          {error && (
            <p className="text-sm text-destructive text-center font-medium">{error}</p>
          )}
        </div>
      </Card>
    </div>
  );
}
