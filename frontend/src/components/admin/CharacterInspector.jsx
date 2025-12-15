import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { useAuth } from '../../contexts/Auth0Context';

// Collapsible Filter Section Component
const FilterSection = ({ label, children, defaultExpanded = false }) => {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);

  return (
    <div className="border-b border-gray-200 last:border-b-0">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center justify-between px-3 py-2.5 text-xs font-semibold text-gray-700 hover:bg-gray-50 uppercase tracking-wide"
      >
        <span>{label}</span>
        <svg
          className={`w-4 h-4 transition-transform text-gray-400 ${isExpanded ? 'rotate-180' : ''}`}
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
        </svg>
      </button>
      {isExpanded && (
        <div className="px-3 pb-3">
          {children}
        </div>
      )}
    </div>
  );
};

// Filter Option List Component
const FilterOptionList = ({ options, selected, onSelect, showCounts = true }) => {
  return (
    <div className="space-y-0.5 max-h-40 overflow-y-auto">
      <button
        onClick={() => onSelect('')}
        className={`w-full text-left px-2 py-1.5 text-xs rounded transition-colors ${
          !selected ? 'bg-blue-100 text-blue-700 font-medium' : 'text-gray-600 hover:bg-gray-100'
        }`}
      >
        All
      </button>
      {options.map(([value, count]) => (
        <button
          key={value}
          onClick={() => onSelect(value)}
          className={`w-full text-left px-2 py-1.5 text-xs rounded flex justify-between items-center transition-colors ${
            selected === value ? 'bg-blue-100 text-blue-700 font-medium' : 'text-gray-600 hover:bg-gray-100'
          }`}
        >
          <span className="truncate flex-1">{value}</span>
          {showCounts && <span className="text-gray-400 ml-2 text-xs">{count}</span>}
        </button>
      ))}
    </div>
  );
};

// Toggle Button Group Component
const ToggleButtonGroup = ({ options, selected, onSelect }) => {
  return (
    <div className="flex gap-1 flex-wrap">
      {options.map(({ value, label }) => (
        <button
          key={String(value)}
          onClick={() => onSelect(selected === value ? null : value)}
          className={`px-2.5 py-1 text-xs rounded transition-colors ${
            selected === value
              ? 'bg-blue-600 text-white font-medium'
              : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
          }`}
        >
          {label}
        </button>
      ))}
    </div>
  );
};

// Active Filter Pills Component
const ActiveFilters = ({ filters, onClear, onClearAll }) => {
  const activeFilters = Object.entries(filters).filter(([key, value]) => {
    if (key === 'sort_by' || key === 'sort_order' || key === 'search') return false;
    if (value === '' || value === null || value === false) return false;
    return true;
  });

  if (activeFilters.length === 0) return null;

  const getFilterLabel = (key, value) => {
    const labels = {
      character_type: `Type: ${value}`,
      race: `Race: ${value}`,
      character_class: `Class: ${value}`,
      campaign_name: `Campaign: ${value}`,
      has_campaigns: value ? 'Has Campaigns' : 'No Campaigns',
      has_portrait: value ? 'Has Portrait' : 'No Portrait',
      include_deleted: 'Show Deleted',
    };
    return labels[key] || `${key}: ${value}`;
  };

  return (
    <div className="flex flex-wrap gap-1 px-3 py-2 bg-blue-50 border-b border-blue-100">
      {activeFilters.map(([key, value]) => (
        <span
          key={key}
          className="inline-flex items-center gap-1 px-2 py-0.5 bg-blue-100 text-blue-700 rounded text-xs"
        >
          {getFilterLabel(key, value)}
          <button
            onClick={() => onClear(key)}
            className="hover:text-blue-900 font-bold"
          >
            ×
          </button>
        </span>
      ))}
      <button
        onClick={onClearAll}
        className="text-xs text-blue-600 hover:text-blue-800 underline ml-1"
      >
        Clear all
      </button>
    </div>
  );
};

const CharacterInspector = () => {
  const [characters, setCharacters] = useState([]);
  const [stats, setStats] = useState(null);
  const [selectedCharacter, setSelectedCharacter] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [editMode, setEditMode] = useState(false);
  const [editedFields, setEditedFields] = useState({});
  const [showFilters, setShowFilters] = useState(true);
  const { getAccessTokenSilently } = useAuth();

  // Filter state
  const [filters, setFilters] = useState({
    search: '',
    character_type: '',
    race: '',
    character_class: '',
    campaign_name: '',
    has_campaigns: null,
    has_portrait: null,
    include_deleted: false,
    sort_by: 'created_at',
    sort_order: 'desc',
  });

  const updateFilter = useCallback((key, value) => {
    setFilters(prev => ({ ...prev, [key]: value }));
  }, []);

  const clearFilter = useCallback((key) => {
    setFilters(prev => ({
      ...prev,
      [key]: key === 'include_deleted' ? false : (key === 'has_campaigns' || key === 'has_portrait' ? null : ''),
    }));
  }, []);

  const clearAllFilters = useCallback(() => {
    setFilters({
      search: '',
      character_type: '',
      race: '',
      character_class: '',
      campaign_name: '',
      has_campaigns: null,
      has_portrait: null,
      include_deleted: false,
      sort_by: 'created_at',
      sort_order: 'desc',
    });
  }, []);

  // Fetch character statistics
  const fetchStats = async () => {
    try {
      const token = await getAccessTokenSilently();
      const response = await fetch('/api/admin/characters/stats', {
        headers: { 'Authorization': `Bearer ${token}` },
      });
      if (!response.ok) throw new Error('Failed to fetch stats');
      const data = await response.json();
      setStats(data);
    } catch (err) {
      console.error('Error fetching stats:', err);
    }
  };

  // Fetch characters list
  const fetchCharacters = async () => {
    try {
      setLoading(true);
      const token = await getAccessTokenSilently();
      const params = new URLSearchParams();
      params.append('limit', '200');

      if (filters.character_type) params.append('character_type', filters.character_type);
      if (filters.race) params.append('race', filters.race);
      if (filters.character_class) params.append('character_class', filters.character_class);
      if (filters.campaign_name) params.append('campaign_name', filters.campaign_name);
      if (filters.has_campaigns !== null) params.append('has_campaigns', filters.has_campaigns);
      if (filters.has_portrait !== null) params.append('has_portrait', filters.has_portrait);
      if (filters.include_deleted) params.append('include_deleted', 'true');
      if (filters.search) params.append('search', filters.search);
      params.append('sort_by', filters.sort_by);
      params.append('sort_order', filters.sort_order);

      const response = await fetch(`/api/admin/characters?${params.toString()}`, {
        headers: { 'Authorization': `Bearer ${token}` },
      });
      if (!response.ok) throw new Error('Failed to fetch characters');
      const data = await response.json();
      setCharacters(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  // Fetch character details
  const fetchCharacterDetails = async (characterId) => {
    try {
      setLoading(true);
      setEditMode(false);
      setEditedFields({});
      const token = await getAccessTokenSilently();
      const response = await fetch(`/api/admin/characters/${characterId}`, {
        headers: { 'Authorization': `Bearer ${token}` },
      });
      if (!response.ok) throw new Error('Failed to fetch character details');
      const data = await response.json();
      setSelectedCharacter(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  // Update character
  const updateCharacter = async () => {
    if (!selectedCharacter || Object.keys(editedFields).length === 0) return;

    try {
      setLoading(true);
      const token = await getAccessTokenSilently();
      const response = await fetch(`/api/admin/characters/${selectedCharacter.character_id}`, {
        method: 'PATCH',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(editedFields),
      });
      if (!response.ok) throw new Error('Failed to update character');
      const data = await response.json();
      setSelectedCharacter(data);
      setEditMode(false);
      setEditedFields({});
      fetchCharacters();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  // Soft delete/restore character
  const toggleDelete = async () => {
    if (!selectedCharacter) return;

    const action = selectedCharacter.is_deleted ? 'restore' : 'delete';
    try {
      setLoading(true);
      const token = await getAccessTokenSilently();
      const response = await fetch(`/api/admin/characters/${selectedCharacter.character_id}/${action}`, {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${token}` },
      });
      if (!response.ok) throw new Error(`Failed to ${action} character`);
      const data = await response.json();
      setSelectedCharacter(data);
      fetchCharacters();
      fetchStats();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStats();
    fetchCharacters();
  }, []);

  // Debounced fetch on filter changes
  useEffect(() => {
    const timer = setTimeout(() => {
      fetchCharacters();
    }, 300);
    return () => clearTimeout(timer);
  }, [filters]);

  // Prepare filter options from stats
  const filterOptions = useMemo(() => {
    if (!stats) return { types: [], races: [], classes: [], campaigns: [] };

    return {
      types: Object.entries(stats.characters_by_type || {}).sort((a, b) => b[1] - a[1]),
      races: Object.entries(stats.characters_by_race || {}).sort((a, b) => b[1] - a[1]),
      classes: Object.entries(stats.characters_by_class || {}).sort((a, b) => b[1] - a[1]),
      campaigns: (stats.available_campaigns || []).map(c => [c, null]),
    };
  }, [stats]);

  const formatDate = (dateStr) => {
    if (!dateStr) return 'N/A';
    return new Date(dateStr).toLocaleString();
  };

  const formatShortDate = (dateStr) => {
    if (!dateStr) return '';
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  };

  const getTypeColor = (type) => {
    switch (type) {
      case 'player': return 'bg-blue-100 text-blue-700';
      case 'npc': return 'bg-green-100 text-green-700';
      case 'creature': return 'bg-red-100 text-red-700';
      default: return 'bg-gray-100 text-gray-700';
    }
  };

  const handleFieldChange = (field, value) => {
    setEditedFields(prev => ({ ...prev, [field]: value }));
  };

  const renderEditableField = (label, field, value, type = 'text') => {
    const isEdited = editedFields.hasOwnProperty(field);
    const displayValue = isEdited ? editedFields[field] : value;

    if (!editMode) {
      return (
        <div>
          <dt className="text-gray-500">{label}</dt>
          <dd className="text-gray-900">{value || 'N/A'}</dd>
        </div>
      );
    }

    return (
      <div>
        <dt className="text-gray-500">{label}</dt>
        <dd>
          {type === 'textarea' ? (
            <textarea
              value={displayValue || ''}
              onChange={(e) => handleFieldChange(field, e.target.value)}
              className={`w-full bg-white border rounded px-2 py-1 text-sm ${isEdited ? 'border-blue-500' : 'border-gray-300'}`}
              rows={3}
            />
          ) : type === 'number' ? (
            <input
              type="number"
              value={displayValue || ''}
              onChange={(e) => handleFieldChange(field, parseInt(e.target.value) || 0)}
              className={`w-full bg-white border rounded px-2 py-1 text-sm ${isEdited ? 'border-blue-500' : 'border-gray-300'}`}
            />
          ) : (
            <input
              type="text"
              value={displayValue || ''}
              onChange={(e) => handleFieldChange(field, e.target.value)}
              className={`w-full bg-white border rounded px-2 py-1 text-sm ${isEdited ? 'border-blue-500' : 'border-gray-300'}`}
            />
          )}
        </dd>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <div className="border-b border-gray-200 bg-white px-6 py-4 shadow-sm">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-semibold text-gray-900">Character Inspector</h1>
            {stats && (
              <div className="flex gap-4 mt-2 text-sm text-gray-600">
                <span>Total: <strong>{stats.total_characters}</strong></span>
                <span>Players: <strong className="text-blue-600">{stats.characters_by_type?.player || 0}</strong></span>
                <span>NPCs: <strong className="text-green-600">{stats.characters_by_type?.npc || 0}</strong></span>
                <span>With Campaigns: <strong className="text-purple-600">{stats.characters_with_campaigns || 0}</strong></span>
                <span>With Portraits: <strong className="text-amber-600">{stats.characters_with_portraits}</strong></span>
              </div>
            )}
          </div>
          <button
            onClick={() => { fetchCharacters(); fetchStats(); }}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium bg-blue-600 hover:bg-blue-700 text-white rounded-lg shadow-sm transition-colors"
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
            Refresh
          </button>
        </div>
      </div>

      <div className="flex h-[calc(100vh-110px)]">
        {/* Filter Panel */}
        <div className={`${showFilters ? 'w-56' : 'w-0'} border-r border-gray-200 bg-white flex flex-col overflow-hidden transition-all`}>
          {showFilters && (
            <>
              {/* Search */}
              <div className="p-3 border-b border-gray-200">
                <div className="relative">
                  <input
                    type="search"
                    value={filters.search}
                    onChange={(e) => updateFilter('search', e.target.value)}
                    placeholder="Search characters..."
                    className="w-full bg-gray-50 border border-gray-200 rounded-md px-3 py-2 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent pr-8"
                  />
                  {filters.search && (
                    <button
                      type="button"
                      className="absolute inset-y-0 right-0 px-2 text-gray-400 hover:text-gray-600"
                      onClick={() => updateFilter('search', '')}
                    >
                      ×
                    </button>
                  )}
                </div>
              </div>

              {/* Sort Options */}
              <div className="p-3 border-b border-gray-200 space-y-2">
                <div className="text-xs font-semibold text-gray-500 uppercase tracking-wide">Sort</div>
                <div className="flex gap-1">
                  <select
                    value={filters.sort_by}
                    onChange={(e) => updateFilter('sort_by', e.target.value)}
                    className="flex-1 bg-gray-50 border border-gray-200 rounded px-2 py-1.5 text-xs text-gray-700"
                  >
                    <option value="created_at">Date Created</option>
                    <option value="name">Name</option>
                    <option value="base_level">Level</option>
                  </select>
                  <button
                    onClick={() => updateFilter('sort_order', filters.sort_order === 'asc' ? 'desc' : 'asc')}
                    className="px-2 py-1.5 bg-gray-50 border border-gray-200 rounded text-xs text-gray-600 hover:bg-gray-100"
                    title={filters.sort_order === 'asc' ? 'Ascending' : 'Descending'}
                  >
                    {filters.sort_order === 'asc' ? '↑' : '↓'}
                  </button>
                </div>
              </div>

              {/* Filter Sections */}
              <div className="flex-1 overflow-y-auto">
                <FilterSection label="Type" defaultExpanded>
                  <FilterOptionList
                    options={filterOptions.types}
                    selected={filters.character_type}
                    onSelect={(v) => updateFilter('character_type', v)}
                  />
                </FilterSection>

                <FilterSection label="Race">
                  <FilterOptionList
                    options={filterOptions.races}
                    selected={filters.race}
                    onSelect={(v) => updateFilter('race', v)}
                  />
                </FilterSection>

                <FilterSection label="Class">
                  <FilterOptionList
                    options={filterOptions.classes}
                    selected={filters.character_class}
                    onSelect={(v) => updateFilter('character_class', v)}
                  />
                </FilterSection>

                <FilterSection label="Campaign">
                  <FilterOptionList
                    options={filterOptions.campaigns}
                    selected={filters.campaign_name}
                    onSelect={(v) => updateFilter('campaign_name', v)}
                    showCounts={false}
                  />
                </FilterSection>

                <FilterSection label="Associations" defaultExpanded>
                  <div className="space-y-3">
                    <div>
                      <div className="text-xs text-gray-500 mb-1.5">Campaigns</div>
                      <ToggleButtonGroup
                        options={[
                          { value: true, label: 'Has' },
                          { value: false, label: 'None' },
                        ]}
                        selected={filters.has_campaigns}
                        onSelect={(v) => updateFilter('has_campaigns', v)}
                      />
                    </div>
                    <div>
                      <div className="text-xs text-gray-500 mb-1.5">Portrait</div>
                      <ToggleButtonGroup
                        options={[
                          { value: true, label: 'Has' },
                          { value: false, label: 'None' },
                        ]}
                        selected={filters.has_portrait}
                        onSelect={(v) => updateFilter('has_portrait', v)}
                      />
                    </div>
                  </div>
                </FilterSection>

                <FilterSection label="Status">
                  <label className="flex items-center gap-2 text-xs text-gray-600 cursor-pointer hover:text-gray-900">
                    <input
                      type="checkbox"
                      checked={filters.include_deleted}
                      onChange={(e) => updateFilter('include_deleted', e.target.checked)}
                      className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                    />
                    Show Deleted Characters
                  </label>
                </FilterSection>
              </div>
            </>
          )}
        </div>

        {/* Toggle Filter Panel Button */}
        <button
          onClick={() => setShowFilters(!showFilters)}
          className="absolute left-0 top-1/2 transform -translate-y-1/2 z-10 bg-white border border-gray-200 rounded-r-md px-1 py-3 shadow-sm hover:bg-gray-50"
          style={{ left: showFilters ? '224px' : '0' }}
        >
          <svg
            className={`w-4 h-4 text-gray-400 transition-transform ${showFilters ? '' : 'rotate-180'}`}
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
          </svg>
        </button>

        {/* Character List */}
        <div className="w-96 border-r border-gray-200 bg-white overflow-hidden flex flex-col">
          {/* Active Filters */}
          <ActiveFilters
            filters={filters}
            onClear={clearFilter}
            onClearAll={clearAllFilters}
          />

          {/* Results Count */}
          <div className="px-4 py-2 border-b border-gray-200 bg-gray-50 flex items-center justify-between">
            <span className="text-xs text-gray-500">
              {loading ? 'Loading...' : `${characters.length} characters`}
            </span>
          </div>

          {error && (
            <div className="m-3 bg-red-50 border border-red-200 rounded-lg p-3">
              <p className="text-red-800 text-sm">{error}</p>
              <button
                onClick={() => setError(null)}
                className="mt-2 text-xs text-red-600 hover:text-red-800 underline"
              >
                Dismiss
              </button>
            </div>
          )}

          <div className="flex-1 overflow-y-auto p-3">
            {loading && characters.length === 0 ? (
              <p className="text-gray-500 text-sm p-2">Loading characters...</p>
            ) : characters.length === 0 ? (
              <p className="text-gray-500 text-sm p-2">No characters match your filters.</p>
            ) : (
              <div className="space-y-2">
                {characters.map((char) => {
                  const isSelected = selectedCharacter?.character_id === char.character_id;
                  return (
                    <div
                      key={char.character_id}
                      onClick={() => fetchCharacterDetails(char.character_id)}
                      className={`p-3 cursor-pointer transition-all rounded-lg border ${
                        isSelected
                          ? 'bg-blue-50 border-blue-300 shadow-sm'
                          : 'bg-white border-gray-200 hover:bg-gray-50 hover:border-gray-300'
                      } ${char.is_deleted ? 'opacity-60' : ''}`}
                    >
                      <div className="flex items-start gap-3">
                        {/* Portrait thumbnail */}
                        {char.portrait_url ? (
                          <img
                            src={char.portrait_url}
                            alt={char.name}
                            className="w-11 h-11 rounded-lg object-cover border border-gray-200 flex-shrink-0"
                          />
                        ) : (
                          <div className="w-11 h-11 rounded-lg bg-gray-100 flex items-center justify-center border border-gray-200 flex-shrink-0">
                            <span className="text-gray-400 text-sm font-medium">{char.name?.[0] || '?'}</span>
                          </div>
                        )}
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-medium text-gray-900 truncate">
                              {char.name}
                            </span>
                            {char.is_deleted && (
                              <span className="inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium bg-gray-600 text-white">
                                DEL
                              </span>
                            )}
                          </div>
                          <div className="text-xs text-gray-500 mt-0.5">
                            {char.race} {char.character_class}
                          </div>
                          <div className="flex items-center gap-2 mt-1.5 flex-wrap">
                            <span className={`inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium ${getTypeColor(char.character_type)}`}>
                              {char.character_type}
                            </span>
                            {char.campaign_count > 0 && (
                              <span className="text-xs text-purple-600" title={char.campaign_names?.join(', ')}>
                                {char.campaign_count} campaign{char.campaign_count !== 1 ? 's' : ''}
                              </span>
                            )}
                            <span className="text-xs text-gray-400 ml-auto">
                              {formatShortDate(char.created_at)}
                            </span>
                          </div>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* Character Details */}
        <div className="flex-1 flex flex-col bg-gray-50 overflow-hidden">
          {!selectedCharacter ? (
            <div className="flex items-center justify-center h-full text-gray-500">
              <div className="text-center">
                <svg className="w-16 h-16 mx-auto text-gray-300 mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                </svg>
                <p className="text-base">Select a character to view details</p>
              </div>
            </div>
          ) : (
            <>
              {/* Sticky Header */}
              <div className="sticky top-0 z-10 bg-white border-b border-gray-200 px-6 py-4 shadow-sm">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-4">
                    {selectedCharacter.portrait_url ? (
                      <img
                        src={selectedCharacter.portrait_url}
                        alt={selectedCharacter.name}
                        className="w-14 h-14 rounded-lg object-cover border-2 border-gray-200"
                      />
                    ) : (
                      <div className="w-14 h-14 rounded-lg bg-gray-100 flex items-center justify-center border-2 border-gray-200">
                        <span className="text-gray-400 text-xl font-medium">{selectedCharacter.name?.[0] || '?'}</span>
                      </div>
                    )}
                    <div>
                      <div className="flex items-center gap-3">
                        <h2 className="text-lg font-semibold text-gray-900">
                          {selectedCharacter.name}
                        </h2>
                        <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getTypeColor(selectedCharacter.character_type)}`}>
                          {selectedCharacter.character_type}
                        </span>
                        {selectedCharacter.is_deleted && (
                          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-gray-600 text-white">
                            Deleted
                          </span>
                        )}
                      </div>
                      <div className="text-sm text-gray-500 mt-1">
                        {selectedCharacter.race} {selectedCharacter.character_class} (Level {selectedCharacter.base_level})
                      </div>
                    </div>
                  </div>
                  <div className="flex gap-2">
                    {editMode ? (
                      <>
                        <button
                          onClick={updateCharacter}
                          disabled={Object.keys(editedFields).length === 0}
                          className="px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-400 text-white rounded-lg font-medium transition-colors"
                        >
                          Save Changes
                        </button>
                        <button
                          onClick={() => { setEditMode(false); setEditedFields({}); }}
                          className="px-4 py-2 bg-white border border-gray-300 hover:bg-gray-50 text-gray-700 rounded-lg font-medium transition-colors"
                        >
                          Cancel
                        </button>
                      </>
                    ) : (
                      <>
                        <button
                          onClick={() => setEditMode(true)}
                          className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium transition-colors"
                        >
                          Edit
                        </button>
                        <button
                          onClick={toggleDelete}
                          className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                            selectedCharacter.is_deleted
                              ? 'bg-green-600 hover:bg-green-700 text-white'
                              : 'bg-red-600 hover:bg-red-700 text-white'
                          }`}
                        >
                          {selectedCharacter.is_deleted ? 'Restore' : 'Delete'}
                        </button>
                      </>
                    )}
                    <button
                      onClick={() => setSelectedCharacter(null)}
                      className="px-4 py-2 bg-white border border-gray-300 hover:bg-gray-50 text-gray-700 rounded-lg font-medium transition-colors"
                    >
                      Close
                    </button>
                  </div>
                </div>
              </div>

              {/* Scrollable Content */}
              <div className="flex-1 overflow-y-auto p-6 space-y-6">
                {/* Basic Info */}
                <div className="bg-white rounded-lg p-5 border border-gray-200 shadow-sm">
                  <h3 className="text-base font-medium mb-3 text-gray-700">Basic Information</h3>
                  <dl className="grid grid-cols-2 gap-4 text-sm">
                    {renderEditableField('Name', 'name', selectedCharacter.name)}
                    {renderEditableField('Race', 'race', selectedCharacter.race)}
                    {renderEditableField('Class', 'character_class', selectedCharacter.character_class)}
                    {renderEditableField('Level', 'base_level', selectedCharacter.base_level, 'number')}
                    <div>
                      <dt className="text-gray-500">External ID</dt>
                      <dd className="font-mono text-xs text-gray-900">{selectedCharacter.external_character_id}</dd>
                    </div>
                    <div>
                      <dt className="text-gray-500">Created By</dt>
                      <dd className="text-gray-900">{selectedCharacter.created_by_email || 'N/A'}</dd>
                    </div>
                    <div>
                      <dt className="text-gray-500">Created At</dt>
                      <dd className="text-gray-900">{formatDate(selectedCharacter.created_at)}</dd>
                    </div>
                    <div>
                      <dt className="text-gray-500">Updated At</dt>
                      <dd className="text-gray-900">{formatDate(selectedCharacter.updated_at)}</dd>
                    </div>
                  </dl>
                </div>

                {/* Ability Scores */}
                <div className="bg-white rounded-lg p-5 border border-gray-200 shadow-sm">
                  <h3 className="text-base font-medium mb-3 text-gray-700">Ability Scores</h3>
                  <dl className="grid grid-cols-6 gap-4 text-sm text-center">
                    {['strength', 'dexterity', 'constitution', 'intelligence', 'wisdom', 'charisma'].map(stat => (
                      <div key={stat} className="bg-gray-50 rounded-lg p-3">
                        <dt className="text-gray-500 uppercase text-xs">{stat.slice(0, 3)}</dt>
                        <dd className="text-2xl font-bold text-gray-900">
                          {editMode ? (
                            <input
                              type="number"
                              value={editedFields[stat] ?? selectedCharacter[stat]}
                              onChange={(e) => handleFieldChange(stat, parseInt(e.target.value) || 0)}
                              className="w-full text-center bg-white border border-gray-300 rounded px-1 text-lg"
                            />
                          ) : (
                            selectedCharacter[stat]
                          )}
                        </dd>
                      </div>
                    ))}
                  </dl>
                </div>

                {/* Voice & Visual */}
                <div className="bg-white rounded-lg p-5 border border-gray-200 shadow-sm">
                  <h3 className="text-base font-medium mb-3 text-gray-700">Voice & Visual</h3>
                  <dl className="grid grid-cols-2 gap-4 text-sm">
                    {renderEditableField('Voice ID', 'voice_id', selectedCharacter.voice_id)}
                    {renderEditableField('Voice Archetype', 'voice_archetype', selectedCharacter.voice_archetype)}
                    {renderEditableField('Gender', 'gender', selectedCharacter.gender)}
                    {renderEditableField('Age Category', 'age_category', selectedCharacter.age_category)}
                    {renderEditableField('Build', 'build', selectedCharacter.build)}
                    {renderEditableField('Height', 'height_description', selectedCharacter.height_description)}
                    {renderEditableField('Attire', 'attire', selectedCharacter.attire)}
                    {renderEditableField('Primary Weapon', 'primary_weapon', selectedCharacter.primary_weapon)}
                  </dl>
                </div>

                {/* Personality */}
                <div className="bg-white rounded-lg p-5 border border-gray-200 shadow-sm">
                  <h3 className="text-base font-medium mb-3 text-gray-700">Personality & Background</h3>
                  <div className="space-y-4 text-sm">
                    {renderEditableField('Backstory', 'backstory', selectedCharacter.backstory, 'textarea')}
                    {renderEditableField('Description', 'description', selectedCharacter.description, 'textarea')}
                    <div>
                      <dt className="text-gray-500 mb-1">Personality Traits</dt>
                      <dd className="text-gray-900">
                        {selectedCharacter.personality_traits?.length > 0
                          ? selectedCharacter.personality_traits.join(', ')
                          : 'None'}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-gray-500 mb-1">Bonds</dt>
                      <dd className="text-gray-900">
                        {selectedCharacter.bonds?.length > 0
                          ? selectedCharacter.bonds.join(', ')
                          : 'None'}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-gray-500 mb-1">Flaws</dt>
                      <dd className="text-gray-900">
                        {selectedCharacter.flaws?.length > 0
                          ? selectedCharacter.flaws.join(', ')
                          : 'None'}
                      </dd>
                    </div>
                  </div>
                </div>

                {/* Campaign Instances */}
                <div className="bg-white rounded-lg p-5 border border-gray-200 shadow-sm">
                  <h3 className="text-base font-medium mb-3 text-gray-700">
                    Campaign Instances ({selectedCharacter.campaign_instances?.length || 0})
                  </h3>
                  {selectedCharacter.campaign_instances?.length > 0 ? (
                    <div className="space-y-2">
                      {selectedCharacter.campaign_instances.map((inst) => (
                        <div key={inst.instance_id} className="bg-gray-50 rounded-lg p-3 text-sm">
                          <div className="flex items-center justify-between">
                            <div className="font-medium text-gray-900">
                              {inst.campaign_name || inst.campaign_id}
                            </div>
                            <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs ${
                              inst.status === 'healthy' ? 'bg-green-100 text-green-700' :
                              inst.status === 'dead' ? 'bg-red-100 text-red-700' :
                              'bg-yellow-100 text-yellow-700'
                            }`}>
                              {inst.status}
                            </span>
                          </div>
                          <div className="text-gray-500 mt-1">
                            Level {inst.current_level} | HP: {inst.hit_points_current}/{inst.hit_points_max} |
                            Interactions: {inst.interaction_count}
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-gray-500 text-sm">No campaign instances.</p>
                  )}
                </div>

                {/* User Associations */}
                <div className="bg-white rounded-lg p-5 border border-gray-200 shadow-sm">
                  <h3 className="text-base font-medium mb-3 text-gray-700">
                    User Associations ({selectedCharacter.user_associations?.length || 0})
                  </h3>
                  {selectedCharacter.user_associations?.length > 0 ? (
                    <div className="space-y-2">
                      {selectedCharacter.user_associations.map((assoc) => (
                        <div key={assoc.association_id} className="bg-gray-50 rounded-lg p-3 text-sm flex items-center justify-between">
                          <div>
                            <div className="font-medium text-gray-900">{assoc.user_email || assoc.user_id}</div>
                            <div className="text-gray-500 text-xs mt-0.5">
                              Granted: {formatDate(assoc.granted_at)}
                            </div>
                          </div>
                          <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs ${
                            assoc.role === 'owner' ? 'bg-purple-100 text-purple-700' :
                            assoc.role === 'editor' ? 'bg-blue-100 text-blue-700' :
                            'bg-gray-100 text-gray-700'
                          }`}>
                            {assoc.role}
                          </span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-gray-500 text-sm">No user associations.</p>
                  )}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default CharacterInspector;
