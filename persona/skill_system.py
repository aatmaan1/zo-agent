"""
Skill System - Dynamic skill discovery and execution
"""
import os
import json
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
import importlib.util

class SkillSystem:
    """
    Manages skills with Sylvan's selection rules:
    - Scan descriptions
    - Select most specific match
    - Load on-demand
    - Never preload unnecessary skills
    """
    
    def __init__(self, skills_paths: List[str] = None):
        self.skills_paths = skills_paths or [
            "./skills",  # Local custom skills
            os.path.expanduser("~/.openclaw/skills"),  # System skills
        ]
        
        self.loaded_skills: Dict[str, Any] = {}
        self.skill_registry: Dict[str, Dict] = {}
        self._scan_skills()
    
    def _scan_skills(self):
        """Scan available skills and build registry."""
        for path in self.skills_paths:
            if not os.path.exists(path):
                continue
                
            for root, dirs, files in os.walk(path):
                # Check if this is a skill directory
                if 'SKILL.md' in files:
                    skill_name = os.path.basename(root)
                    skill_md_path = os.path.join(root, 'SKILL.md')
                    
                    # Parse skill metadata
                    metadata = self._parse_skill_md(skill_md_path)
                    
                    self.skill_registry[skill_name] = {
                        'name': skill_name,
                        'path': root,
                        'metadata': metadata,
                        'loaded': False
                    }
    
    def _parse_skill_md(self, path: str) -> Dict[str, Any]:
        """Parse SKILL.md to extract metadata."""
        metadata = {
            'name': '',
            'description': '',
            'triggers': [],
            'dependencies': []
        }
        
        try:
            with open(path, 'r') as f:
                content = f.read()
            
            # Extract name from first heading or frontmatter
            lines = content.split('\n')
            for line in lines[:20]:  # Check first 20 lines
                if line.startswith('# '):
                    metadata['name'] = line[2:].strip()
                elif line.startswith('name:'):
                    metadata['name'] = line.split(':', 1)[1].strip()
                elif line.startswith('description:'):
                    metadata['description'] = line.split(':', 1)[1].strip()
                elif 'TRIGGERS:' in line or 'triggers:' in line.lower():
                    # Look for triggers in next few lines
                    idx = lines.index(line)
                    for trigger_line in lines[idx:idx+10]:
                        if trigger_line.strip().startswith('-'):
                            metadata['triggers'].append(trigger_line.strip()[1:].strip())
            
            # If no explicit metadata, use first paragraph as description
            if not metadata['description']:
                for line in lines:
                    if line.strip() and not line.startswith('#'):
                        metadata['description'] = line.strip()
                        break
                        
        except Exception as e:
            print(f"Error parsing skill {path}: {e}")
        
        return metadata
    
    def find_skill(self, task_description: str) -> Optional[str]:
        """
        Find the most appropriate skill for a task.
        
        Args:
            task_description: What the user wants to do
        
        Returns:
            Skill name or None
        """
        task_lower = task_description.lower()
        matches = []
        
        for skill_name, skill_info in self.skill_registry.items():
            description = skill_info['metadata'].get('description', '').lower()
            triggers = [t.lower() for t in skill_info['metadata'].get('triggers', [])]
            
            # Check for matches
            score = 0
            
            # Direct trigger match (highest score)
            for trigger in triggers:
                if trigger in task_lower:
                    score += 10
            
            # Description keyword match
            desc_words = set(description.split())
            task_words = set(task_lower.split())
            overlap = desc_words.intersection(task_words)
            score += len(overlap)
            
            if score > 0:
                matches.append((skill_name, score))
        
        if not matches:
            return None
        
        # Sort by score and return best match
        matches.sort(key=lambda x: x[1], reverse=True)
        return matches[0][0]
    
    def load_skill(self, skill_name: str) -> Optional[Dict]:
        """
        Load a skill on-demand.
        
        Args:
            skill_name: Name of skill to load
        
        Returns:
            Skill module/info or None
        """
        if skill_name in self.loaded_skills:
            return self.loaded_skills[skill_name]
        
        if skill_name not in self.skill_registry:
            return None
        
        skill_info = self.skill_registry[skill_name]
        skill_path = skill_info['path']
        
        try:
            # Load SKILL.md content
            skill_md_path = os.path.join(skill_path, 'SKILL.md')
            with open(skill_md_path, 'r') as f:
                skill_content = f.read()
            
            # Check for Python implementation
            skill_py_path = os.path.join(skill_path, 'skill.py')
            if os.path.exists(skill_py_path):
                # Load as module
                spec = importlib.util.spec_from_file_location(
                    f"skill_{skill_name}", 
                    skill_py_path
                )
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                
                self.loaded_skills[skill_name] = {
                    'info': skill_info,
                    'content': skill_content,
                    'module': module,
                    'execute': getattr(module, 'execute', None)
                }
            else:
                # Just the markdown instructions
                self.loaded_skills[skill_name] = {
                    'info': skill_info,
                    'content': skill_content,
                    'module': None,
                    'execute': None
                }
            
            skill_info['loaded'] = True
            return self.loaded_skills[skill_name]
            
        except Exception as e:
            print(f"Error loading skill {skill_name}: {e}")
            return None
    
    def execute_skill(self, skill_name: str, **kwargs) -> Any:
        """
        Execute a loaded skill.
        
        Args:
            skill_name: Name of skill
            **kwargs: Arguments for skill execution
        
        Returns:
            Skill execution result
        """
        skill = self.load_skill(skill_name)
        if not skill:
            return {'error': f'Skill {skill_name} not found'}
        
        execute_func = skill.get('execute')
        if execute_func:
            try:
                return execute_func(**kwargs)
            except Exception as e:
                return {'error': str(e)}
        else:
            # Return instructions if no executable
            return {
                'instructions': skill['content'],
                'note': 'This skill provides guidance but no automated execution'
            }
    
    def get_skill_help(self, skill_name: str = None) -> str:
        """Get help text for skills."""
        if skill_name:
            skill = self.load_skill(skill_name)
            if skill:
                return skill['content'][:1000]  # First 1000 chars
            return f"Skill '{skill_name}' not found"
        
        # List all available skills
        help_text = "**Available Skills:**\n\n"
        for name, info in self.skill_registry.items():
            desc = info['metadata'].get('description', 'No description')[:100]
            help_text += f"• **{name}**: {desc}...\n"
        
        return help_text
    
    def auto_select_and_execute(self, task: str, **kwargs) -> Dict[str, Any]:
        """
        Automatically select and execute the best skill for a task.
        
        Args:
            task: Task description
            **kwargs: Arguments for skill
        
        Returns:
            Result with skill used and output
        """
        skill_name = self.find_skill(task)
        
        if not skill_name:
            return {
                'success': False,
                'skill_used': None,
                'result': None,
                'message': 'No matching skill found for this task'
            }
        
        result = self.execute_skill(skill_name, **kwargs)
        
        return {
            'success': 'error' not in result,
            'skill_used': skill_name,
            'result': result,
            'message': f'Executed skill: {skill_name}'
        }
