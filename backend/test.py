#!/usr/bin/env python3
"""
Test script for CrowdCntr - Simulates audience members sending reactions and questions
Usage: python test_session.py <SESSION_CODE>
"""

import asyncio
import random
import sys
from datetime import datetime
import socketio

# Sample questions to send
SAMPLE_QUESTIONS = [
    "Can you explain that last concept again?",
    "What's the difference between async and sync?",
    "How does this work with large datasets?",
    "Could you show an example?",
    "I'm confused about the implementation",
    "What are the performance implications?",
    "Can this be used in production?",
    "How do we handle errors?",
    "What about security concerns?",
    "Is there a simpler way to do this?",
    "Great explanation, thanks!",
    "This is really helpful",
    "Could you slow down a bit?",
    "Can we see the code for this?",
    "I'm lost, can you review?",
]

REACTION_TYPES = ['speed_up', 'slow_down', 'show_code', 'lost']

class AudienceMember:
    def __init__(self, member_id: int, session_code: str):
        self.member_id = member_id
        self.session_code = session_code
        self.sio = socketio.AsyncClient()
        self.connected = False
        
    async def connect(self):
        try:
            await self.sio.connect(
                f'http://localhost:8000?sessionCode={self.session_code}&role=audience',
                socketio_path='/socket.io',
                wait_timeout=10,
                transports=['websocket']
            )
            self.connected = True
            print(f"[Member {self.member_id}] Connected to session {self.session_code}")
        except Exception as e:
            print(f"[Member {self.member_id}] Failed to connect: {e}")
            
    async def send_reaction(self):
        if not self.connected:
            return
            
        reaction_type = random.choice(REACTION_TYPES)
        await self.sio.emit('reaction', {'type': reaction_type})
        print(f"[Member {self.member_id}] Sent reaction: {reaction_type}")
        
    async def send_question(self):
        if not self.connected:
            return
            
        question = random.choice(SAMPLE_QUESTIONS)
        await self.sio.emit('question', {'text': question})
        print(f"[Member {self.member_id}] Asked: {question}")
        
    async def simulate(self, duration: int = 300):
        """Simulate audience member activity for specified duration (seconds)"""
        await self.connect()
        
        if not self.connected:
            return
            
        start_time = asyncio.get_event_loop().time()
        
        while asyncio.get_event_loop().time() - start_time < duration:
            # Random wait between 1-5 seconds (increased frequency)
            await asyncio.sleep(random.uniform(1, 5))
            
            # 80% chance to send reaction, 20% chance to send question (more reactions)
            if random.random() < 0.8:
                await self.send_reaction()
            else:
                await self.send_question()
                
        await self.sio.disconnect()
        print(f"[Member {self.member_id}] Disconnected")

async def main():
    if len(sys.argv) < 2:
        print("Usage: python test_session.py <SESSION_CODE>")
        print("Example: python test_session.py ABC123")
        sys.exit(1)
        
    session_code = sys.argv[1].upper()
    num_members = int(sys.argv[2]) if len(sys.argv) > 2 else 20  # Increased from 5 to 20
    duration = int(sys.argv[3]) if len(sys.argv) > 3 else 300
    
    print(f"\n{'='*60}")
    print(f"CrowdCntr Test Session")
    print(f"{'='*60}")
    print(f"Session Code: {session_code}")
    print(f"Simulating: {num_members} audience members")
    print(f"Duration: {duration} seconds")
    print(f"Started at: {datetime.now().strftime('%H:%M:%S')}")
    print(f"{'='*60}\n")
    
    # Create audience members
    members = [AudienceMember(i+1, session_code) for i in range(num_members)]
    
    # Run all simulations concurrently
    tasks = [member.simulate(duration) for member in members]
    
    try:
        await asyncio.gather(*tasks)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
    
    print(f"\n{'='*60}")
    print(f"Test completed at: {datetime.now().strftime('%H:%M:%S')}")
    print(f"{'='*60}\n")

if __name__ == "__main__":
    asyncio.run(main())
